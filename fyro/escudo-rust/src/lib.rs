//! Motor do escudo do Fyro. O navegador carrega esta DLL e fala com ela pelas
//! funções `fyro_*` abaixo, só com tipos de C: ponteiros, tamanhos e textos UTF-8
//! terminados em zero. Nenhum pânico atravessa a fronteira: cada função o segura
//! e devolve o valor de "falhou".

use adblock::lists::{FilterSet, ParseOptions};
use adblock::request::Request;
use adblock::resources::{PermissionMask, Resource};
use adblock::Engine;
use std::ffi::{c_char, CStr, CString};
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::{ptr, slice};

pub struct Motor(Engine);

/// Resposta de `fyro_verificar`.
pub const PASSA: i32 = 0;
pub const BLOQUEIA: i32 = 1;
pub const REDIRECIONA: i32 = 2;

fn texto<'a>(p: *const c_char) -> Option<&'a str> {
    if p.is_null() {
        return None;
    }
    unsafe { CStr::from_ptr(p) }.to_str().ok()
}

fn bytes<'a>(p: *const u8, n: usize) -> &'a [u8] {
    if p.is_null() || n == 0 {
        &[]
    } else {
        unsafe { slice::from_raw_parts(p, n) }
    }
}

fn para_c(s: String) -> *mut c_char {
    CString::new(s.replace('\0', "")).map_or(ptr::null_mut(), CString::into_raw)
}

/// Permissão das listas do próprio uBO: podem usar os scriptlets "trusted-*".
pub const CONFIAVEL: u8 = 1;

/// Monta o motor. `comuns` e `confiaveis` são listas juntas, uma regra por linha;
/// só as confiáveis podem usar os scriptlets mais poderosos.
pub fn montar(comuns: &str, confiaveis: &str) -> Engine {
    let mut regras = FilterSet::new(false);
    regras.add_filter_list(comuns.to_string(), ParseOptions::default());
    let opcoes = ParseOptions { permissions: PermissionMask::from_bits(CONFIAVEL), ..Default::default() };
    regras.add_filter_list(confiaveis.to_string(), opcoes);
    Engine::new_with_filter_set(regras)
}

/// Junta os recursos (scriptlets e redirecionamentos) no formato do adblock-resources.
pub fn usar_recursos(motor: &mut Engine, json: &[u8]) -> bool {
    match serde_json::from_slice::<Vec<Resource>>(json) {
        Ok(recursos) => {
            motor.use_resources(recursos);
            true
        }
        Err(_) => false,
    }
}

/// Decide sobre um pedido. `redirecionar` recebe a URL nova quando a resposta é REDIRECIONA.
pub fn verificar(motor: &Engine, url: &str, origem: &str, tipo: &str) -> (i32, Option<String>) {
    let Ok(pedido) = Request::new(url, origem, tipo, "GET") else {
        return (PASSA, None);
    };
    let r = motor.check_network_request(&pedido);
    if !r.should_block() {
        return match r.rewritten_url {
            Some(nova) => (REDIRECIONA, Some(nova)),
            None => (PASSA, None),
        };
    }
    match r.redirect {
        Some(nova) => (REDIRECIONA, Some(nova)),
        None => (BLOQUEIA, None),
    }
}

/// O que esconder e o que rodar numa página, em JSON:
/// `{"esconder": [...seletores], "script": "...", "generico": bool}`.
pub fn cosmetico(motor: &Engine, url: &str) -> String {
    let r = motor.url_cosmetic_resources(url);
    serde_json::json!({
        "esconder": r.hide_selectors,
        "excecoes": r.exceptions,
        "script": r.injected_script,
        "generico": !r.generichide,
    })
    .to_string()
}

/// Seletores genéricos de classes e ids vistos na página, em JSON (lista de seletores).
pub fn por_classes(motor: &Engine, classes: &[String], ids: &[String], excecoes: &[String]) -> String {
    let exc: std::collections::HashSet<String> = excecoes.iter().cloned().collect();
    serde_json::to_string(&motor.hidden_class_id_selectors(classes, ids, &exc)).unwrap_or_default()
}

fn seguro<T>(falhou: T, f: impl FnOnce() -> T) -> T {
    catch_unwind(AssertUnwindSafe(f)).unwrap_or(falhou)
}

// ---- interface C ----------------------------------------------------------

/// Versão da interface. O navegador recusa uma DLL de outra versão.
#[no_mangle]
pub extern "C" fn fyro_versao() -> u32 {
    2
}

/// Monta o motor a partir das listas comuns e das confiáveis (as do uBO). Nulo se falhar.
#[no_mangle]
pub extern "C" fn fyro_motor_das_listas(
    comuns: *const u8,
    n_comuns: usize,
    confiaveis: *const u8,
    n_confiaveis: usize,
) -> *mut Motor {
    seguro(ptr::null_mut(), || {
        let a = String::from_utf8_lossy(bytes(comuns, n_comuns));
        let b = String::from_utf8_lossy(bytes(confiaveis, n_confiaveis));
        Box::into_raw(Box::new(Motor(montar(&a, &b))))
    })
}

/// Abre um motor guardado por `fyro_guardar`. Nulo se o arquivo for de outra versão.
#[no_mangle]
pub extern "C" fn fyro_motor_guardado(dados: *const u8, n: usize) -> *mut Motor {
    seguro(ptr::null_mut(), || {
        let mut motor = Engine::default();
        match motor.deserialize(bytes(dados, n)) {
            Ok(()) => Box::into_raw(Box::new(Motor(motor))),
            Err(_) => ptr::null_mut(),
        }
    })
}

/// Guarda o motor em bytes. Devolve o tamanho em `*n`; solte com `fyro_soltar_bytes`.
#[no_mangle]
pub extern "C" fn fyro_guardar(motor: *const Motor, n: *mut usize) -> *mut u8 {
    seguro(ptr::null_mut(), || {
        let (Some(m), false) = (unsafe { motor.as_ref() }, n.is_null()) else {
            return ptr::null_mut();
        };
        let dados = m.0.serialize().into_boxed_slice();
        unsafe { *n = dados.len() };
        Box::into_raw(dados) as *mut u8
    })
}

#[no_mangle]
pub extern "C" fn fyro_soltar_bytes(dados: *mut u8, n: usize) {
    if !dados.is_null() {
        let _ = seguro((), || unsafe {
            drop(Box::from_raw(ptr::slice_from_raw_parts_mut(dados, n)));
        });
    }
}

/// Junta os recursos (JSON do adblock-resources). Falso se o JSON não servir.
#[no_mangle]
pub extern "C" fn fyro_recursos(motor: *mut Motor, json: *const u8, n: usize) -> bool {
    seguro(false, || match unsafe { motor.as_mut() } {
        Some(m) => usar_recursos(&mut m.0, bytes(json, n)),
        None => false,
    })
}

/// PASSA, BLOQUEIA ou REDIRECIONA. No último caso, `*nova` recebe a URL nova
/// (solte com `fyro_soltar_texto`).
#[no_mangle]
pub extern "C" fn fyro_verificar(
    motor: *const Motor,
    url: *const c_char,
    origem: *const c_char,
    tipo: *const c_char,
    nova: *mut *mut c_char,
) -> i32 {
    seguro(PASSA, || {
        let (Some(m), Some(url)) = (unsafe { motor.as_ref() }, texto(url)) else {
            return PASSA;
        };
        let (resposta, destino) =
            verificar(&m.0, url, texto(origem).unwrap_or(""), texto(tipo).unwrap_or("other"));
        if !nova.is_null() {
            unsafe { *nova = destino.map_or(ptr::null_mut(), para_c) };
        }
        resposta
    })
}

/// JSON de `cosmetico`. Solte com `fyro_soltar_texto`.
#[no_mangle]
pub extern "C" fn fyro_cosmetico(motor: *const Motor, url: *const c_char) -> *mut c_char {
    seguro(ptr::null_mut(), || match (unsafe { motor.as_ref() }, texto(url)) {
        (Some(m), Some(url)) => para_c(cosmetico(&m.0, url)),
        _ => ptr::null_mut(),
    })
}

/// Recebe `{"classes": [...], "ids": [...], "excecoes": [...]}` e devolve a lista de
/// seletores a esconder, em JSON. Solte com `fyro_soltar_texto`.
#[no_mangle]
pub extern "C" fn fyro_por_classes(motor: *const Motor, pedido: *const c_char) -> *mut c_char {
    seguro(ptr::null_mut(), || {
        let (Some(m), Some(p)) = (unsafe { motor.as_ref() }, texto(pedido)) else {
            return ptr::null_mut();
        };
        let v: serde_json::Value = serde_json::from_str(p).unwrap_or_default();
        let lista = |k: &str| -> Vec<String> {
            v[k].as_array()
                .map(|a| a.iter().filter_map(|x| x.as_str().map(String::from)).collect())
                .unwrap_or_default()
        };
        para_c(por_classes(&m.0, &lista("classes"), &lista("ids"), &lista("excecoes")))
    })
}

#[no_mangle]
pub extern "C" fn fyro_soltar_texto(t: *mut c_char) {
    if !t.is_null() {
        let _ = seguro((), || unsafe { drop(CString::from_raw(t)) });
    }
}

#[no_mangle]
pub extern "C" fn fyro_motor_soltar(motor: *mut Motor) {
    if !motor.is_null() {
        let _ = seguro((), || unsafe { drop(Box::from_raw(motor)) });
    }
}

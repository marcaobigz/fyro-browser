//! Mede o motor: tempo para montar, tamanho guardado, tempo para abrir e velocidade por pedido.
//! Uso: cargo run --release --example medir
use fyro_escudo::*;
use std::time::Instant;

fn main() {
    let pasta = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("listas");
    let (mut listas, mut confiaveis) = (String::new(), String::new());
    let mut nomes: Vec<_> = std::fs::read_dir(&pasta).unwrap().flatten().map(|e| e.path()).collect();
    nomes.sort();
    for p in nomes.iter().filter(|p| p.extension().is_some_and(|e| e == "txt")) {
        let alvo = if p.file_name().unwrap().to_string_lossy().starts_with("ubo-") { &mut confiaveis } else { &mut listas };
        alvo.push_str(&std::fs::read_to_string(p).unwrap());
        alvo.push('\n');
    }
    let regras = listas.lines().chain(confiaveis.lines()).filter(|l| !l.trim().is_empty() && !l.starts_with('!')).count();
    println!("regras nas listas: {regras}");

    let t = Instant::now();
    let mut motor = montar(&listas, &confiaveis);
    println!("montar: {} ms", t.elapsed().as_millis());
    let t = Instant::now();
    let ok = usar_recursos(&mut motor, &std::fs::read(pasta.join("recursos.json")).unwrap());
    println!("recursos: {ok} em {} ms", t.elapsed().as_millis());

    let guardado = motor.serialize();
    println!("guardado: {} KB", guardado.len() / 1024);
    let t = Instant::now();
    let mut aberto = adblock::Engine::default();
    aberto.deserialize(&guardado).unwrap();
    println!("abrir guardado: {} ms", t.elapsed().as_millis());

    let casos = [
        ("https://securepubads.g.doubleclick.net/tag/js/gpt.js", "https://www.uol.com.br/", "script", -1),
        ("https://www.google-analytics.com/analytics.js", "https://g1.globo.com/", "script", -1),
        ("https://connect.facebook.net/en_US/fbevents.js", "https://www.magazineluiza.com.br/", "script", BLOQUEIA),
        ("https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js", "https://example.com/", "script", -1),
        ("https://www.uol.com.br/static/app.js", "https://www.uol.com.br/", "script", PASSA),
        ("https://upload.wikimedia.org/wikipedia/commons/a.png", "https://pt.wikipedia.org/", "image", PASSA),
        ("https://github.githubassets.com/assets/app.js", "https://github.com/", "script", PASSA),
    ];
    let mut falhas = 0;
    for (url, origem, tipo, esperado) in casos {
        let (r, nova) = verificar(&motor, url, origem, tipo);
        let ok = if esperado < 0 { r != PASSA } else { r == esperado };
        if !ok { falhas += 1; }
        println!("{} {r} {url}{}", if ok { "ok   " } else { "FALHA" },
                 nova.map(|n| format!(" -> {}", &n[..n.len().min(40)])).unwrap_or_default());
    }

    let n = 200_000;
    let t = Instant::now();
    for i in 0..n {
        let (u, o, ty, _) = casos[i % casos.len()];
        std::hint::black_box(verificar(&aberto, u, o, ty));
    }
    println!("por pedido: {:.2} µs", t.elapsed().as_secs_f64() * 1e6 / n as f64);

    let c = cosmetico(&motor, "https://www.youtube.com/watch?v=x");
    let v: serde_json::Value = serde_json::from_str(&c).unwrap();
    let s = v["script"].as_str().unwrap_or("").len();
    println!("cosmético youtube: {} bytes de script", s);
    if s < 1000 { falhas += 1; println!("FALHA sem scriptlets no YouTube"); }
    println!("falhas: {falhas}");
}

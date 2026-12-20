/* Instalador de mentira para o teste de atualização: só deixa uma marca. */
#include <stdio.h>
#include <stdlib.h>
int main(int argc, char** argv) {
  const char* marca = getenv("FYRO_TESTE_MARCA");
  if (!marca) return 1;
  FILE* f = fopen(marca, "w");
  if (!f) return 2;
  for (int i = 1; i < argc; i++) fprintf(f, "%s\n", argv[i]);
  fclose(f);
  return 0;
}

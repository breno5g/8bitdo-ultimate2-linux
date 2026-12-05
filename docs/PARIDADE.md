# Paridade com o 8BitDo Ultimate Software V2

Documento de desenvolvimento: cada função do app oficial (versão 1.16, Ultimate 2 Wireless, modo X), o que ela faz lá e
o estado no `u2gui`. Referências: telas capturadas do app oficial rodando no Wine e uma gravação dele reagindo ao
controle real (gatilhos, analógicos e botões), com os valores do controle registrados ao lado de cada quadro.

Legenda: **=** igual · **V** funciona, visual diferente · **F** comportamento diferente ou faltando · **X** fora do
escopo (o projeto não implementa no protocolo) · **+** só no `u2gui`.

## Geral

| # | Função | Original | Estado |
|---|---|---|---|
| G1 | Barra de título | própria: logo, nome, engrenagem, minimizar, maximizar, fechar | V (barra nativa do sistema; a engrenagem fica no canto da página) |
| G2 | Fonte | no Wine, Arial | = (Liberation Sans / Arimo, as métricas da Arial) |
| G3 | Ícones e fotos | imagens próprias | = (lidas da cópia instalada do app oficial; sem ela, desenhos) |
| G4 | Paleta e medidas | `#171717`, `#80D5FF`, `#296785`…; janela de 1080 × 738 de conteúdo | = (posições medidas em pixels) |
| G5 | Formas arredondadas | antialiasing | = (pílulas, chaves, puxadores, discos e arcos desenhados com Pillow) |

## Conexão e Início

| # | Função | Original | Estado |
|---|---|---|---|
| C1 | Sem controle | tela "Please connect the 8BitDo device via a USB cable" + ajuda | F (o `u2gui` mostra o início com aviso) |
| H1 | Nome do controle | "Ultimate 2 Wireless Controller" | = |
| H2 | Foto do controle | render oficial | = |
| H3 | Tipo de conexão | ícone do receptor a 60 % | = |
| H4 | Bateria | ícone + % quando o controle informa | V |
| H5 | Profiles / Firmware | quadrados cinza arredondados, hover mais claro | = |
| H6 | Ajuda (?) | abre a ajuda | V (abre a documentação do projeto) |
| H7 | Vários controles | setas para alternar | X |
| H8 | Botões apertados no início | (não observado) | + acende os botões (útil no DInput sem fio) |

## Perfis

| # | Função | Original | Estado |
|---|---|---|---|
| P1 | Lista dos 3 slots | ícone do slot a 60 % (azul = em uso), nome ou "Null", hover, clique abre o perfil | = |
| P2 | Menu ••• | Move to Profile 2/3, Rename, Copy, Deactivate, Delete | F (Renomear, Ativar/Desativar, Restaurar padrões) |
| P3 | Create a new profile / Profile List | perfis salvos no PC | X (no lugar: Fazer backup / Restaurar backup, mesma forma) |

## Configurações de um perfil

| # | Função | Original | Estado |
|---|---|---|---|
| S1 | Voltar para Profiles | seta de 80 px + texto, quadrado cinza no hover | = |
| S2 | Abas | Mapping, Macros, Stick, Trigger, Vibration, RGB, Motion (esta em negrito) | V (sem Macros: as abas seguintes ficam uma posição à esquerda) |
| S3 | Perfil atual | ícone do slot, "Current Profile:", ícone da plataforma + nome, em `#BBBBBB` | = |
| S4 | Coluna de ajustes | 518 px de altura com barra de rolagem branca de 3 px quando não cabe | = |

### Mapping

| # | Função | Original | Estado |
|---|---|---|---|
| M1 | Frente / Verso | glyph da função de cada botão + linha guia horizontal com curvas de 45° até o botão | = (rotas medidas no original) |
| M2 | Verso | render com a etiqueta do controle | = |
| M3 | Escolher função | página com os glyphs do próprio seletor (18 funções); ponto sob a atual; clique aplica | = (as funções extras do `u2gui` ficam em "Mais funções") |
| M4 | Botão apertado | nada acontece | = |
| M5 | Front / Back | botões; o aberto azul, texto em negrito | = |
| M6 | Restaurar todos os botões | — | + |
| M7 | Macros | aba própria | X |

### Stick

| # | Função | Original | Estado |
|---|---|---|---|
| K1 | Alcance L/R | slider de dois polegares 0–100 com os valores embaixo | = |
| K2 | Inverter X/Y (L, R), trocar analógicos, trocar D-pad | chaves | = |
| K3 | Disco | disco azul de raio fixo sobre cada analógico, com cruz fina | = |
| K4 | Posição ao vivo | cursor brilhante em centro + (x, y) × raio; desviado: borda branca no disco, centro com anel escuro e ponto azul, linha até o cursor e intensidade 0–100 ao lado (à direita ou à esquerda, acima ou abaixo conforme a direção) | = |
| K5 | Botões apertados | nada acontece | = |

### Trigger

| # | Função | Original | Estado |
|---|---|---|---|
| T1 | Alcance L/R, trocar LT/RT | slider de dois polegares, chave | = |
| T2 | Arcos | quarto de círculo azul de 5 px saindo de cada gatilho na vista de cima | = |
| T3 | Pressão ao vivo | o cursor desliza da base (solto) à ponta (100 %); porcentagem inteira (para baixo) em azul ao lado, do lado de dentro; some em repouso | = |

### Vibration

| # | Função | Original | Estado |
|---|---|---|---|
| V1 | Força L/R | slider 0–5 com marcas brancas e números | = |
| V2 | Teste | segurar o gatilho anima anéis azuis no fim do grip do mesmo lado (e vibra o motor) | V (anéis iguais; o motor ainda não vibra) |
| V3 | Vibração nos gatilhos | — | + (aparece abaixo, com a barra de rolagem) |

### RGB

| # | Função | Original | Estado |
|---|---|---|---|
| R1 | Modos | painel com abas Default / Custom | V (Dinâmico, Roda, Personalizado, Desligado, com roda de cores) |
| R2 | Sincronizar esquerda/direita | caixa "Sync left/right RGB" | F |
| R3 | LEDs na foto | anéis de 12 segmentos largos; clique escolhe um LED; Ctrl para vários | V (mostram as cores do controle; sem seleção múltipla) |

### Motion

| # | Função | Original | Estado |
|---|---|---|---|
| O1 | Mapear o sensor | painel "Map motion sensing to:" + lista arredondada (Close, …) | = |

## Firmware e Configurações

| # | Função | Original | Estado |
|---|---|---|---|
| F1 | Dispositivos e versão | cartões do controle (azul) e do receptor; "Current Firmware Version V…" | = |
| F2 | Lista de versões, Log, Update | baixa e grava firmware | X (aviso de que o firmware se atualiza pelo app oficial) |
| D1 | Engrenagem | diálogo General / About sobre a janela escurecida a 40 % | = |
| D2 | Idioma | lista | = |
| D3 | Atualização automática, beta, minimizar | caixas | X |
| D4 | Informações do dispositivo | — | + (na aba About) |

## Validação cega

Para cada caso, uma captura do original e uma do `u2gui` no mesmo estado (mesmos valores do controle da gravação),
cortadas na área de conteúdo de 1080 × 738 e chamadas só de `original.png` e `reproducao.png`, foram julgadas por um
agente que não conhece o projeto. 18 casos: início, perfis, mapeamento (frente, verso, seletor), analógicos (repouso e
desviados), gatilhos (solto, 6 %, 100 %), vibração (parado e testando), RGB, Motion, firmware, diálogo e botões apertados.

| Rodada | Resultado |
|---|---|
| 1 | 18 diferentes: fonte, setas, cantos retos, sliders, toggles, discos, arcos, linhas guia, seletor, diálogo |
| 2 | 18 diferentes, quase só em 1–3 px e peso de fonte, além das diferenças estruturais (Macros, engrenagem, RGB, firmware) |
| 3 | 18 diferentes: as estruturais, mais ajustes de 1–3 px (linhas guia, rótulos, Motion, firmware, diálogo), corrigidos depois |
| 4 | 18 diferentes: as estruturais (abaixo), a renderização do texto (o Wine desenha a Arial com traço um pouco mais grosso), a fase da animação dos anéis de vibração, a posição do cursor do analógico direito na diagonal (3–4 px) e do gatilho perto do repouso (3 px), e o estado do quadro (coluna rolada no original); a aba Motion e as linhas do verso foram corrigidas depois |

Diferenças estruturais que continuam, por decisão (ver `DESIGN.md`): a aba Macros, a engrenagem dentro da janela (a
barra de título é a do sistema), "Back up" / "Restore backup" no lugar de "Create a new profile" / "Profile List", o
painel de RGB do `u2gui`, a lista de firmwares e o botão Update, as seções de atualização do diálogo, a seção
"Vibração nos gatilhos", "Mais funções" no seletor e "Restaurar todos os botões" no mapeamento.

As ferramentas (gravação, harness que monta cada estado, geração dos pares) ficam fora do repositório, porque usam
capturas do app oficial.

## Pendências

C1, P2 (mover, copiar, excluir), R2, a aba Macros, a vibração física no teste e a lista de firmwares.

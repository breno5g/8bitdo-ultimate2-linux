"""Interface language: Portuguese source strings are the keys, ``EN`` holds their English text."""
import os

LANGS = {"pt": "Português (Brasil)", "en": "English"}
LANG = "pt"                       # set at startup by the app (settings, else the system language)


def system_lang(env=os.environ):
    """"pt" when the first non-empty of LANGUAGE/LC_ALL/LC_MESSAGES/LANG is Portuguese, else "en"."""
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = env.get(var, "").split(":")[0]
        if value:
            return "pt" if value.lower().startswith("pt") else "en"
    return "en"


def _(text):
    return EN.get(text, text) if LANG == "en" else text


EN = {
    "Editar o perfil ativo": "Edit the active profile",
    "Recarregar": "Reload",
    "Restaurar backup": "Restore backup",
    "Backup": "Backup",
    "Voltar": "Back",
    "Perfil {}": "Profile {}",
    "Botão {}": "Button {}",
    "função atual: {}": "current function: {}",
    "Padrões restaurados.": "Defaults restored.",
    "Este perfil está vazio: os valores são os padrões do app. Ele é criado assim que você mudar algo.": "This profile is empty: the values are the app defaults. It is created as soon as you change something.",
    "LED {} (personalizado)": "LED {} (custom)",
    "Editando: {}": "Editing: {}",
    "Vibração nos gatilhos": "Trigger rumble",
    "Ativar": "Enable",
    "Ativação": "Activation",
    "Sensibilidade": "Sensitivity",
    "Compensação de zona morta": "Dead zone compensation",
    "Velocidade da roda": "Wheel speed",
    "no perfil padrão (sem perfil custom)": "on the default profile (no custom profile)",
    "Analógico esquerdo": "Left stick",
    "Analógico direito": "Right stick",
    "Gatilho LT": "LT trigger",
    "Gatilho RT": "RT trigger",
    "Restaurar todos os botões": "Reset all buttons",
    "Desligado": "Off",
    "Segurar o botão": "Hold the button",
    "Apertar liga/desliga": "Press to toggle",
    "no Perfil {}": "on Profile {}",
    "Clique num botão do controle para escolher a função dele. L4/R4: botões extras do ombro · PL/PR: botões traseiros · ★: estrela/turbo.":
        "Click a button on the controller to choose its function. L4/R4: extra shoulder buttons · PL/PR: back buttons · ★: star/turbo.",
    "Botão de ativação": "Activation button",
    "O controle está {}. As mudanças do Perfil {} são salvas, mas só aparecem quando você ativa esse perfil no botão de perfil do controle.": "The controller is {}. Changes to Profile {} are saved, but only take effect once you activate that profile with the controller's profile button.",
    "Perfil ativo no controle: {}": "Profile active on the controller: {}",
    "padrão": "default",
    "Alterações pendentes…": "Pending changes…",
    "Salvando no controle…": "Saving to the controller…",
    "Aplicando tema de LED…": "Applying LED theme…",
    "Lendo do controle…": "Reading from the controller…",
    "Restaurando…": "Restoring…",
    "Configuração lida do controle. As mudanças são salvas automaticamente.": "Configuration read from the controller. Changes are saved automatically.",
    "Fazendo backup…": "Backing up…",
    "Erro": "Error",
    "Restaurar": "Restore",
    "Substituir toda a configuração do controle por este backup?": "Replace the controller's whole configuration with this backup?",
    "Backup restaurado e verificado.": "Backup restored and verified.",
    "verificação falhou: o controle não guardou o que foi enviado": "verification failed: the controller did not keep what was sent",
    "verificação falhou": "verification failed",
    "✓ Salvo no controle ({} bytes).": "✓ Saved to the controller ({} bytes).",
    "✓ Tema de LED aplicado: {}.": "✓ LED theme applied: {}.",
    "Arquivo inválido ({} bytes, esperado {}).": "Invalid file ({} bytes, expected {}).",
    "Dispositivo: {}\nModo: {}\nEdição: {} ({})": "Device: {}\nMode: {}\nEdition: {} ({})",
    "Backup salvo em {}": "Backup saved to {}",
    "Recentes": "Recent",
    "Mapeamento": "Mapping",
    "Analógicos": "Sticks",
    "Gatilhos": "Triggers",
    "Vibração": "Vibration",
    "Movimento": "Motion",
    "Perfis": "Profiles",
    "Dinâmico": "Dynamic",
    "Roda": "Wheel",
    "Personalizado": "Custom",
    "Preto": "Black",
    "Linhas": "Outline",
    "Cor do desenho": "Drawing color",
    "Automática (pela edição)": "Automatic (from the edition)",
    "Rosa": "Pink",
    "Dinâmico · cor": "Dynamic · color",
    "Dinâmico · fundo": "Dynamic · background",
    "Roda · cor": "Wheel · color",
    "Roda · fundo": "Wheel · background",
    "Personalizado · todos": "Custom · all",
    "Controle desligado ou fora de alcance. Ligue-o: ele será lido automaticamente.":
        "Controller off or out of range. Turn it on: it will be read automatically.",
    "O modo DInput sem fio permite testar os botões e analógicos, mas não permite ler nem gravar a configuração.":
        "Wireless DInput lets you test buttons and sticks, but cannot read or write the configuration.",
    "DInput sem fio: apenas teste de entradas.": "Wireless DInput: input preview only.",
    "Para editar as configurações, volte ao XInput: desligue o controle e ligue-o só com Home, sem "
    "segurar A, B, X ou Y. Ou conecte o cabo USB.":
        "To edit settings, return to XInput: turn the controller off and back on with Home alone, "
        "without holding A, B, X or Y. Or connect the USB cable.",
    "Não é possível editar as configurações no DInput sem fio.": "Settings cannot be edited in wireless DInput.",
    "Teste os botões e analógicos aqui.": "Test buttons and sticks here.",
    "Clique num botão do controle para escolher a função dele. P1/P2: botões traseiros · ★: estrela/turbo.":
        "Click a button on the controller to choose its function. P1/P2: back buttons · ★: star/turbo.",
    "Atenção: o controle está conectado pelo Bluetooth, mas você está editando a configuração do modo X (receptor). "
    "O Bluetooth usa a configuração do modo D, então estas mudanças NÃO valem nele. Para editar o que vale no "
    "Bluetooth, desconecte o receptor e ligue o cabo USB com a chave em D.":
        "Warning: the controller is connected over Bluetooth, but you are editing the X-mode configuration (receiver). "
        "Bluetooth uses the D-mode configuration, so these changes do NOT apply there. To edit what applies on "
        "Bluetooth, unplug the receiver and connect the USB cable with the switch on D.",
    "Somente leitura no Bluetooth: ligue o cabo USB (chave em D) para mudar.":
        "Read-only over Bluetooth: connect the USB cable (switch on D) to change it.",
    "Controle conectado pelo Bluetooth, que não permite ler nem gravar a configuração.":
        "Controller connected over Bluetooth, which cannot read or write the configuration.",
    "Mostrando a última configuração lida pelo cabo, em {} (somente leitura); é a que vale no Bluetooth. Para mudar, "
    "ligue o cabo USB com a chave em D.":
        "Showing the last configuration read over the cable, on {} (read-only); it is the one Bluetooth uses. To "
        "change it, connect the USB cable with the switch on D.",
    "Ligue o cabo USB (chave em D) uma vez para o programa guardar e mostrar a configuração.":
        "Connect the USB cable (switch on D) once so the program keeps and shows the configuration.",
    "Bateria: {}%.": "Battery: {}%.",
    "Bluetooth: somente leitura.": "Bluetooth: read-only.",
    "Início": "Home",
    "Perfis no controle": "Profiles on the controller",
    "Fazer backup": "Back up",
    "Clique num perfil para configurá-lo. O ícone azul marca o perfil em uso no controle.": "Click a profile to configure it. The blue icon marks the profile the controller is using.",
    "Vazio": "Empty",
    "Renomear": "Rename",
    "Desativar": "Deactivate",
    "Restaurar padrões": "Restore defaults",
    "Firmware": "Firmware",
    "Versão atual do firmware: {}": "Current firmware version: {}",
    "A atualização de firmware não é feita por este app: use o app oficial (no Windows ou pelo Wine) para atualizar.": "This app does not update the firmware: use the official app (on Windows or through Wine) for that.",
    "Configurações": "Settings",
    "Geral": "General",
    "Sobre": "About",
    "Idioma": "Language",
    "Configurador open source do 8BitDo Ultimate 2 para Linux. Sem vínculo com a 8BitDo.": "Open-source 8BitDo Ultimate 2 configurator for Linux. Not affiliated with 8BitDo.",
    "Perfil atual:": "Current profile:",
    "Frente": "Front",
    "Verso": "Back",
    "Inverter eixo X": "Invert X-axis",
    "Inverter eixo Y": "Invert Y-axis",
    "Trocar analógicos esquerdo e direito": "Swap the left and right sticks",
    "Trocar D-pad e analógico esquerdo": "Swap D-pad and left stick",
    "Trocar LT e RT": "Swap LT and RT",
    "Vibração esquerda": "Left vibration",
    "Vibração direita": "Right vibration",
    "Mapear o sensor de movimento para:": "Map motion sensing to:",
    "Clique num LED do controle para pintar só ele.": "Click an LED on the controller to paint only that one.",
}

#!/usr/bin/env python3
"""Monta o servidor do Discord do HCraft: cargos, categorias, canais, permissões,
modo lento, limites de voz, AutoMod e mensagens fixadas.

Uso:  python3 criar_servidor.py
Pede o TOKEN do bot e o ID do servidor (ou use as variáveis DISCORD_TOKEN e
DISCORD_GUILD). O bot precisa estar no servidor com permissão de Administrador.
Pode rodar de novo: o que já existe é ajustado, não duplicado.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from getpass import getpass

API = "https://discord.com/api/v10"
IP, VERSAO = "mine.hcraft.online", "26.3"

# ---- Permissões (bits da API do Discord) ----
P = {n: 1 << b for n, b in dict(
    KICK=1, BAN=2, ADMIN=3, REACT=6, VIEW=10, SEND=11, MANAGE_MSG=13, EMBED=14,
    ATTACH=15, HISTORY=16, EXT_EMOJI=18, CONNECT=20, SPEAK=21, MUTE=22, DEAFEN=23,
    MOVE=24, VAD=25, NICK=26, MANAGE_NICK=27, APP_CMDS=31, THREADS=35,
    SEND_THREADS=38, TIMEOUT=40).items()}


def bits(*nomes):
    v = 0
    for n in nomes:
        v |= P[n]
    return v


EVERYONE_BASE = bits("VIEW", "SEND", "HISTORY", "REACT", "EMBED", "ATTACH", "EXT_EMOJI",
                     "CONNECT", "SPEAK", "VAD", "NICK", "APP_CMDS", "SEND_THREADS")

CARGOS = [  # nome, cor, permissões, aparece separado na lista de membros
    ("👑 Dono", 0xF1C40F, bits("ADMIN"), True),
    ("🛡️ Staff", 0x3498DB, bits("KICK", "BAN", "MANAGE_MSG", "TIMEOUT", "MUTE", "DEAFEN",
                                 "MOVE", "MANAGE_NICK"), True),
    ("⛏️ Membro", 0x2ECC71, 0, True),
]

# ---- Estrutura: (categoria, [(tipo, nome, opções)]) ----
# tipo 0 = texto, 2 = voz. Opções: topic, slow (segundos), limit (pessoas), perm
TEXTO, VOZ = 0, 2
ESTRUTURA = [
    ("📌 INFORMAÇÕES", [
        (TEXTO, "👋・bem-vindo", dict(topic="Boas-vindas! Leia o #regras para liberar o servidor.", perm="publico_leitura")),
        (TEXTO, "📜・regras", dict(topic="Regras do Discord e do Minecraft. Reaja ✅ para liberar o servidor.", perm="publico_leitura")),
        (TEXTO, "📢・anúncios", dict(topic="Atualizações, manutenções e eventos.", perm="leitura")),
        (TEXTO, "🌍・ip-do-servidor", dict(topic=f"IP: {IP} | Versão {VERSAO} | Original e pirata", perm="leitura")),
    ]),
    ("💬 COMUNIDADE", [
        (TEXTO, "💬・conversa", dict(topic="Chat geral. Respeite as regras!", perm="membro")),
        (TEXTO, "🎵・comandos-música", dict(topic="Comandos do bot de música só aqui.", perm="membro")),
    ]),
    ("🔊 VOZ", [
        (VOZ, "🔊 Conversa 1", dict(perm="membro")),
        (VOZ, "🔊 Conversa 2", dict(perm="membro")),
        (VOZ, "⛏️ Jogando Mine 1", dict(limit=5, perm="membro")),
        (VOZ, "⛏️ Jogando Mine 2", dict(limit=5, perm="membro")),
        (VOZ, "⛏️ Jogando Mine 3", dict(limit=5, perm="membro")),
    ]),
    ("🎫 ATENDIMENTO", [
        (TEXTO, "🎫・atendimento", dict(topic="Suporte. 1 mensagem a cada 30 min: explique tudo de uma vez.", slow=1800, perm="membro")),
        (TEXTO, "💡・sugestões", dict(topic="Sugira adições, remoções ou ideias para o servidor de Minecraft. 1 a cada 1 h.", slow=3600, perm="sugestoes")),
        (VOZ, "🔊 Atendimento 1", dict(limit=2, perm="membro")),
        (VOZ, "🔊 Atendimento 2", dict(limit=2, perm="membro")),
    ]),
    ("📦 CONTEÚDO", [
        (TEXTO, "🎨・texturas", dict(topic="Repositório de texture packs. Siga o modelo fixado.", slow=120, perm="repositorio")),
        (TEXTO, "✨・shaders", dict(topic="Repositório de shaders. Siga o modelo fixado.", slow=120, perm="repositorio")),
        (TEXTO, "🧩・mods", dict(topic="Repositório de mods. Siga o modelo fixado.", slow=120, perm="repositorio")),
    ]),
]

# ---- Textos ----
REGRAS = f"""# 📜 Regras do HCraft

**💬 No Discord**
**1.** Respeito sempre. Sem xingamentos, preconceito, ameaças ou bullying.
**2.** Sem spam, flood, correntes ou divulgação de outros servidores.
**3.** Nada de conteúdo +18, gore ou links suspeitos.
**4.** Use cada canal para o assunto dele.
**5.** Não marque a Staff sem motivo. Para ajuda, use o #🎫・atendimento.

**⛏️ No Minecraft ({IP})**
**6.** Proibido hack, X-ray, fly, auto-clicker ou cliente trapaceiro.
**7.** Proibido griefing: não destrua nem roube o que é dos outros.
**8.** Proibido explorar bugs. Achou um? Avise no atendimento.
**9.** Sua senha do AuthMe é só sua. Não passe para ninguém.
**10.** A decisão da Staff vale. Discordou? Fale com calma no atendimento.

Quebrar as regras pode dar aviso, silenciamento ou banimento.

✅ **Reaja na mensagem de verificação abaixo para liberar o servidor.**"""

IP_MSG = f"""# 🌍 Como entrar no HCraft

**IP:** `{IP}`
**Versão:** {VERSAO}
**Conta:** aceita **original e pirata** ✅

**🔐 Primeira vez no servidor (AuthMe)**
1. Entre no servidor e digite no chat: `/register suasenha suasenha`
2. Nas próximas vezes, digite: `/login suasenha`
3. ⚠️ **Não use a mesma senha** do seu e-mail, Discord ou de outros jogos.

Esqueceu a senha? Peça ajuda no #🎫・atendimento.
O status (online e jogadores) aparece na mensagem abaixo."""

BEM_VINDO = """# 👋 Bem-vindo ao HCraft!

Para ver o resto do servidor:
1. Leia as regras em {regras}
2. Reaja ✅ na mensagem de verificação de lá

Pronto! Você vira ⛏️ Membro e todos os canais aparecem."""

ATENDIMENTO = """# 🎫 Como pedir ajuda
Escreva **tudo em uma mensagem só** (modo lento de 30 min):
• Seu nick no jogo
• O que aconteceu
• Print, se tiver

A Staff vai responder num **tópico** criado na sua mensagem. Continue a conversa por lá (o tópico não tem modo lento)."""

SUGESTOES = """# 💡 Como sugerir
Use o modelo (1 sugestão por hora):
**Tipo:** Adição / Remoção / Ideia nova
**Sugestão:** o que você quer
**Por quê:** como isso melhora o servidor

Vote com 👍 ou 👎. Para discutir uma ideia, abra um **tópico** na mensagem."""

MUSICA = """# 🎵 Bot de música
Os comandos de música funcionam só aqui e nos canais 🔊 Conversa 1 e 🔊 Conversa 2.
Entre num desses canais de voz e use `/play nome da música`."""


def repositorio(tipo):
    return f"""# 📦 Repositório de {tipo}
Poste **um item por mensagem** neste formato:
**Nome:**
**Versão do Minecraft:** (diga se é compatível com a **{VERSAO}**)
**Link:** (site oficial, Modrinth ou CurseForge)
**Print:** anexe uma imagem

💬 Quer comentar um post? Abra um **tópico** nele. Conversa solta aqui será apagada."""


def carregar_env():
    """Lê DISCORD_TOKEN e DISCORD_GUILD do arquivo .env ao lado do script."""
    arq = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if os.path.exists(arq):
        for linha in open(arq):
            if "=" in linha and not linha.lstrip().startswith("#"):
                k, v = linha.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def perguntar(texto):
    if "--apagar-sobras" in sys.argv:
        return "s"
    try:
        return input(texto)
    except EOFError:
        return "n"


class Discord:
    def __init__(self, token):
        self.token = token

    def req(self, metodo, rota, corpo=None, fatal=True):
        dados = json.dumps(corpo).encode() if corpo is not None else None
        r = urllib.request.Request(API + rota, data=dados, method=metodo, headers={
            "Authorization": f"Bot {self.token}",
            "Content-Type": "application/json",
            "User-Agent": "DiscordBot (servidor-minecraft, 1.0)",
        })
        while True:
            try:
                with urllib.request.urlopen(r) as resp:
                    txt = resp.read()
                    return json.loads(txt) if txt else None
            except urllib.error.HTTPError as e:
                corpo_err = e.read().decode()
                if e.code == 429:  # limite de velocidade: espera e tenta de novo
                    time.sleep(json.loads(corpo_err).get("retry_after", 1) + 0.5)
                    continue
                if fatal:
                    raise SystemExit(f"Erro {e.code} em {metodo} {rota}: {corpo_err}")
                print(f"  ⚠ não deu ({e.code}) em {rota}: {corpo_err[:200]}")
                return None


def ow(alvo, allow=0, deny=0):
    return {"id": alvo, "type": 0, "allow": str(allow), "deny": str(deny)}


def permissoes(modo, eve, membro, staff):
    """Permissões de um canal. @everyone = quem ainda não se verificou."""
    staff_all = ow(staff, bits("VIEW", "SEND", "HISTORY", "MANAGE_MSG", "CONNECT", "SPEAK", "THREADS", "SEND_THREADS"))
    ler = bits("VIEW", "HISTORY")
    falar = bits("SEND", "REACT", "THREADS", "SEND_THREADS")
    if modo == "publico_leitura":   # todos veem, ninguém escreve (reagir em reação existente funciona)
        return [ow(eve, ler, falar), ow(membro, ler, falar), staff_all]
    if modo == "leitura":           # só membros veem, só staff escreve
        return [ow(eve, 0, bits("VIEW")), ow(membro, ler, falar), staff_all]
    if modo == "membro":
        return [ow(eve, 0, bits("VIEW")), ow(membro, ler | bits("SEND", "REACT", "CONNECT", "SPEAK", "VAD")), staff_all]
    if modo == "sugestoes":         # membros postam, mas só clicam nas reações 👍/👎 que o bot pôs
        return [ow(eve, 0, bits("VIEW")),
                ow(membro, ler | bits("SEND", "THREADS", "SEND_THREADS"), bits("REACT")), staff_all]
    if modo == "repositorio":       # arquivos e links liberados; comentários em tópicos
        return [ow(eve, 0, bits("VIEW")),
                ow(membro, ler | bits("SEND", "ATTACH", "EMBED", "REACT", "THREADS", "SEND_THREADS")), staff_all]
    if modo == "categoria":
        return [ow(eve, 0, bits("VIEW")), ow(membro, ler), staff_all]
    raise ValueError(modo)


def automod(d, gid, staff_ids):
    print("\n🛡️ AutoMod")
    existentes = {r["name"] for r in (d.req("GET", f"/guilds/{gid}/auto-moderation/rules", fatal=False) or [])}
    bloquear = lambda msg: {"type": 1, "metadata": {"custom_message": msg}}
    regras = [
        {"name": "Anti-spam", "trigger_type": 3, "actions": [bloquear("Mensagem bloqueada: parece spam.")]},
        {"name": "Excesso de menções", "trigger_type": 5,
         "trigger_metadata": {"mention_total_limit": 5, "mention_raid_protection_enabled": True},
         "actions": [bloquear("Muitas menções numa mensagem."), {"type": 3, "metadata": {"duration_seconds": 600}}]},
        {"name": "Palavras ofensivas (lista do Discord)", "trigger_type": 4,
         "trigger_metadata": {"presets": [1, 2, 3]}, "actions": [bloquear("Linguagem não permitida.")]},
        {"name": "Palavras ofensivas (PT)", "trigger_type": 1,
         "trigger_metadata": {"keyword_filter": [
             "fdp", "filho da puta", "arrombad*", "vagabund*", "desgraçad*", "vsf", "vai se fude*",
             "tnc", "toma no cu", "pnc", "otári*", "retardad*"]},
         "actions": [bloquear("Linguagem não permitida.")]},
        {"name": "Links suspeitos e convites", "trigger_type": 1,
         "trigger_metadata": {"keyword_filter": [
             "*discord.gg/*", "*discord.com/invite*", "*discordapp.com/invite*", "*dsc.gg*",
             "*bit.ly/*", "*tinyurl*", "*grabify*", "*iplogger*", "*2no.co*", "*free nitro*",
             "*nitro grátis*", "*nitro gratis*", "*steamcommunity.ru*", "*steamcomunnity*"]},
         "actions": [bloquear("Link bloqueado. Peça para a Staff se for confiável.")]},
    ]
    for r in regras:
        if r["name"] in existentes:
            print(f"  = {r['name']} já existe")
            continue
        r.update(event_type=1, enabled=True, exempt_roles=staff_ids)
        if d.req("POST", f"/guilds/{gid}/auto-moderation/rules", r, fatal=False):
            print(f"  + {r['name']}")


def postar(d, canal_id, texto, fixar=True):
    msg = d.req("POST", f"/channels/{canal_id}/messages", {"content": texto})
    if fixar and msg:
        d.req("PUT", f"/channels/{canal_id}/pins/{msg['id']}", fatal=False)
    return msg


def main():
    print("=== Servidor Discord do HCraft ===\n")
    carregar_env()
    token = os.environ.get("DISCORD_TOKEN") or getpass("Cole o TOKEN do bot (não aparece na tela): ").strip()
    gid = os.environ.get("DISCORD_GUILD") or input("Cole o ID do servidor: ").strip()
    d = Discord(token)

    guild = d.req("GET", f"/guilds/{gid}")
    print(f"\nServidor: {guild['name']}\n")
    eve = gid  # o cargo @everyone tem o mesmo ID do servidor

    # @everyone com permissões básicas (sem @everyone/@here, sem criar convites)
    d.req("PATCH", f"/guilds/{gid}/roles/{eve}", {"permissions": str(EVERYONE_BASE)})
    print("👥 Cargos")
    roles = {c["name"]: c for c in d.req("GET", f"/guilds/{gid}/roles")}
    cargo = {}
    for nome, cor, perms, hoist in CARGOS:
        corpo = {"name": nome, "color": cor, "permissions": str(perms), "hoist": hoist, "mentionable": nome != "👑 Dono"}
        if nome in roles:
            cargo[nome] = roles[nome]["id"]
            d.req("PATCH", f"/guilds/{gid}/roles/{cargo[nome]}", corpo, fatal=False)
            print(f"  = {nome} (ajustado)")
        else:
            cargo[nome] = d.req("POST", f"/guilds/{gid}/roles", corpo)["id"]
            print(f"  + {nome}")
    membro, staff = cargo["⛏️ Membro"], cargo["🛡️ Staff"]

    print("\n📁 Canais")
    canais = d.req("GET", f"/guilds/{gid}/channels")
    por_nome = {(c["name"], c.get("parent_id")): c for c in canais}
    ids, novos, posicoes, manter = {}, set(), [], set()
    pos = 0
    for cat_nome, filhos in ESTRUTURA:
        cat_corpo = {"name": cat_nome, "type": 4, "permission_overwrites": permissoes("categoria", eve, membro, staff)}
        cat = por_nome.get((cat_nome, None))
        if cat:
            d.req("PATCH", f"/channels/{cat['id']}", {k: v for k, v in cat_corpo.items() if k != "type"})
            print(f"  = {cat_nome}")
        else:
            cat = d.req("POST", f"/guilds/{gid}/channels", cat_corpo)
            print(f"  + {cat_nome}")
        manter.add(cat["id"])
        posicoes.append({"id": cat["id"], "position": pos})
        pos += 1
        for tipo, nome, op in filhos:
            corpo = {"name": nome, "type": tipo, "parent_id": cat["id"],
                     "permission_overwrites": permissoes(op["perm"], eve, membro, staff)}
            if tipo == TEXTO:
                corpo["topic"] = op.get("topic", "")
                corpo["rate_limit_per_user"] = op.get("slow", 0)
            else:
                corpo["user_limit"] = op.get("limit", 0)
            ch = por_nome.get((nome, cat["id"]))
            if ch:
                d.req("PATCH", f"/channels/{ch['id']}", {k: v for k, v in corpo.items() if k != "type"})
                print(f"      = {nome}")
            else:
                ch = d.req("POST", f"/guilds/{gid}/channels", corpo)
                novos.add(nome)
                print(f"      + {nome}" + (f"  (limite {op['limit']})" if op.get("limit") else "")
                      + (f"  (modo lento {op['slow'] // 60} min)" if op.get("slow") else ""))
            ids[nome] = ch["id"]
            manter.add(ch["id"])
            posicoes.append({"id": ch["id"], "position": pos})
            pos += 1
    d.req("PATCH", f"/guilds/{gid}/channels", posicoes, fatal=False)

    # Canais que sobraram (ex.: #geral padrão ou da versão antiga do script)
    sobras = [c for c in d.req("GET", f"/guilds/{gid}/channels") if c["id"] not in manter]
    if sobras:
        print("\nEstes canais não fazem parte da estrutura nova:")
        for c in sobras:
            print(f"   - {c['name']}")
        if perguntar("Apagar todos eles? (s/N): ").strip().lower() == "s":
            for c in sorted(sobras, key=lambda c: c["type"] == 4):  # canais antes das categorias
                d.req("DELETE", f"/channels/{c['id']}", fatal=False)
            print("  🗑 apagados")

    # Mensagens fixadas (só em canal recém-criado, para não repetir)
    print("\n✉ Mensagens")
    textos = {
        "👋・bem-vindo": BEM_VINDO.format(regras=f"<#{ids['📜・regras']}>"),
        "📜・regras": REGRAS,
        "🌍・ip-do-servidor": IP_MSG,
        "🎫・atendimento": ATENDIMENTO,
        "💡・sugestões": SUGESTOES,
        "🎵・comandos-música": MUSICA,
        "🎨・texturas": repositorio("texturas"),
        "✨・shaders": repositorio("shaders"),
        "🧩・mods": repositorio("mods"),
    }
    for canal, texto in textos.items():
        texto = texto.replace("#🎫・atendimento", f"<#{ids['🎫・atendimento']}>")
        if canal in novos:
            postar(d, ids[canal], texto)
            print(f"  📌 {canal}")
        else:
            print(f"  = {canal} (já existia, não repostei)")

    automod(d, gid, [staff, cargo["👑 Dono"]])

    # Mensagens automáticas do sistema vão para o #bem-vindo
    d.req("PATCH", f"/guilds/{gid}", {"system_channel_id": ids["👋・bem-vindo"]}, fatal=False)

    print("\n✅ Estrutura pronta!")
    print("Agora siga o GUIA.md a partir do passo 3 (Carl-bot, música e status).")


if __name__ == "__main__":
    main()

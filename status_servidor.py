#!/usr/bin/env python3
"""Mostra no #ip-do-servidor se o servidor de Minecraft está online e quantos
jogadores tem. Atualiza uma mensagem a cada 2 minutos enquanto estiver rodando.

Uso:  python3 status_servidor.py
Usa o mesmo bot do criar_servidor.py. Pare com Ctrl+C.
"""
import json
import os
import sys
import time
import urllib.request
from getpass import getpass

from criar_servidor import IP, VERSAO, Discord, carregar_env

CANAL = "🌍・ip-do-servidor"
INTERVALO = 120  # segundos
ARQ_MSG = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".status_msg.json")


def consultar():
    r = urllib.request.Request(f"https://api.mcsrvstat.us/3/{IP}",
                               headers={"User-Agent": "status-discord/1.0"})
    try:
        with urllib.request.urlopen(r, timeout=20) as resp:
            return json.loads(resp.read())
    except Exception as e:
        print(f"  ⚠ não consegui consultar: {e}")
        return None


def texto(info):
    agora = int(time.time())
    if info is None:
        estado = "⚪ **Status indisponível** no momento"
    elif info.get("online"):
        j = info.get("players", {})
        estado = f"🟢 **Online** · 👥 **{j.get('online', 0)}/{j.get('max', '?')}** jogadores"
    else:
        estado = "🔴 **Offline** (manutenção ou reiniciando)"
    return (f"## 📡 Status do servidor\n{estado}\n"
            f"`{IP}` · versão {VERSAO}\n-# Atualizado <t:{agora}:R>")


def main():
    carregar_env()
    token = os.environ.get("DISCORD_TOKEN") or getpass("Cole o TOKEN do bot (não aparece na tela): ").strip()
    gid = os.environ.get("DISCORD_GUILD") or input("Cole o ID do servidor: ").strip()
    d = Discord(token)
    canal = next((c for c in d.req("GET", f"/guilds/{gid}/channels") if c["name"] == CANAL), None)
    if not canal:
        raise SystemExit(f"Canal {CANAL} não encontrado. Rode o criar_servidor.py antes.")

    msg_id = None
    if os.path.exists(ARQ_MSG):
        msg_id = json.load(open(ARQ_MSG)).get(canal["id"])
    if not msg_id:  # procura a mensagem de status que o bot já postou (ex.: rodando no GitHub)
        eu = d.req("GET", "/users/@me")["id"]
        for m in d.req("GET", f"/channels/{canal['id']}/messages?limit=30"):
            if m["author"]["id"] == eu and m["content"].startswith("## 📡 Status"):
                msg_id = m["id"]
                break
    uma_vez = "--uma-vez" in sys.argv
    if not uma_vez:
        print(f"Atualizando {CANAL} a cada {INTERVALO // 60} min. Ctrl+C para parar.")
    while True:
        conteudo = texto(consultar())
        ok = msg_id and d.req("PATCH", f"/channels/{canal['id']}/messages/{msg_id}",
                              {"content": conteudo}, fatal=False)
        if not ok:  # primeira vez ou mensagem apagada: cria outra
            msg_id = d.req("POST", f"/channels/{canal['id']}/messages", {"content": conteudo})["id"]
            json.dump({canal["id"]: msg_id}, open(ARQ_MSG, "w"))
        print(time.strftime("%H:%M"), conteudo.splitlines()[1])
        if uma_vez:
            break
        time.sleep(INTERVALO)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nParado.")

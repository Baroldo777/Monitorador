import json
import time
from datetime import datetime
from pathlib import Path
from playwright.sync_api import sync_playwright

URL_JOGO = "https://diplomacia.com.tr"
PERFIL_SESSAO = str(Path("./sessao_diplomacy").resolve())
ARQUIVO_SAIDA = Path("dados_coletados.json")
INTERVALO_SEGUNDOS = 300  # 5 minutos entre ciclos

# IMPORTANTE: Substitua os seletores abaixo pelos seletores reais (F12 -> Inspecionar)
SELETORES = {
    # Busca e perfil
    "lupa_busca": "input[type='search']",
    "resultado_perfil": ".resultado-perfil a",
    "bloco_dados_perfil": ".perfil-info",
    "botao_artigos_publicados": "text=Artigos publicados",
    "lista_links_artigos": ".lista-artigos a",
    "titulo_artigo": "h1, .artigo-titulo",
    "corpo_artigo": ".artigo-conteudo",

    # Aba Negócios e Mercado
    "aba_negocios": "text=Negócios",
    "linhas_ofertas": ".mercado-lista .oferta",  # cada linha de preço/estoque
    "preco_oferta": ".preco",
    "estoque_oferta": ".estoque",

    # Bolsa de Diamantes
    "menu_bolsa": "text=Bolsa",
    "preco_bolsa": ".bolsa-melhor-preco",
}

ITENS_MERCADO = ["Couro", "Ouro", "Petróleo"]


def rolar_ate_o_fim(page, pausa=0.6):
    altura_anterior = 0
    while True:
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        time.sleep(pausa)
        altura_atual = page.evaluate("document.body.scrollHeight")
        if altura_atual == altura_anterior:
            break
        altura_anterior = altura_atual


def pesquisar_perfil_e_artigos(page, nome_jogador: str) -> dict:
    page.goto(URL_JOGO, wait_until="domcontentloaded")
    campo_busca = page.locator(SELETORES["lupa_busca"]).first
    campo_busca.fill(nome_jogador)
    campo_busca.press("Enter")
    page.wait_for_timeout(1500)

    page.locator(SELETORES["resultado_perfil"]).first.click()
    page.wait_for_load_state("networkidle")
    rolar_ate_o_fim(page)

    dados_perfil = page.locator(SELETORES["bloco_dados_perfil"]).inner_text()

    # Abre os artigos publicados do perfil
    page.locator(SELETORES["botao_artigos_publicados"]).first.click()
    page.wait_for_load_state("networkidle")
    rolar_ate_o_fim(page)

    links = page.locator(SELETORES["lista_links_artigos"]).evaluate_all(
        "els => els.map(e => e.href).filter(Boolean)"
    )

    artigos = []
    for url in links:
        page.goto(url, wait_until="domcontentloaded")
        rolar_ate_o_fim(page)
        titulo = page.locator(SELETORES["titulo_artigo"]).first.inner_text()
        corpo = page.locator(SELETORES["corpo_artigo"]).first.inner_text()
        artigos.append({"url": url, "titulo": titulo.strip(), "conteudo": corpo.strip()})

    return {
        "jogador": nome_jogador,
        "perfil_texto": dados_perfil.strip(),
        "total_artigos": len(artigos),
        "artigos": artigos,
    }


def coletar_mercado(page) -> dict:
    page.goto(URL_JOGO, wait_until="domcontentloaded")
    page.locator(SELETORES["aba_negocios"]).first.click()
    page.wait_for_load_state("networkidle")

    mercado = {}
    for item in ITENS_MERCADO:
        page.locator(f"text={item}").first.click()
        page.wait_for_load_state("networkidle")
        rolar_ate_o_fim(page)

        ofertas = []
        linhas = page.locator(SELETORES["linhas_ofertas"])
        for i in range(linhas.count()):
            linha = linhas.nth(i)
            preco = linha.locator(SELETORES["preco_oferta"]).inner_text().strip()
            estoque = linha.locator(SELETORES["estoque_oferta"]).inner_text().strip()
            ofertas.append({"preco": preco, "estoque": estoque})

        mercado[item] = {
            "mais_barato": ofertas[0] if ofertas else None,
            "mais_caro_lista": ofertas[-1] if ofertas else None,
            "ofertas": ofertas,
        }

    return mercado


def coletar_bolsa(page) -> str:
    page.locator(SELETORES["menu_bolsa"]).first.click()
    page.wait_for_load_state("networkidle")
    return page.locator(SELETORES["preco_bolsa"]).first.inner_text().strip()


def main():
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=PERFIL_SESSAO,
         args=["--no-sandbox", "--disable-dev-shm-usage"]   
            headless=False,
        )
        page = context.new_page()
        page.goto(URL_JOGO, wait_until="domcontentloaded")

        input("Faça login manualmente no navegador (se ainda não estiver logado) e pressione ENTER aqui...")

        alvo = input("Qual jogador deseja pesquisar? (ex: Dudu): ").strip() or "Dudu"

        while True:
            coleta = {
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "perfil": pesquisar_perfil_e_artigos(page, alvo),
                "mercado": coletar_mercado(page),
                "bolsa_diamantes": coletar_bolsa(page),
            }

            ARQUIVO_SAIDA.write_text(
                json.dumps(coleta, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            print(f"[{coleta['timestamp']}] Coleta salva em {ARQUIVO_SAIDA}")
            time.sleep(INTERVALO_SEGUNDOS)


if __name__ == "__main__":
    main()
  

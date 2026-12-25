<div align="center">

<img src="docs/brand/f1-logo.png" alt="F1" width="260">

<br><br>

**Painel de estratégia de corrida da Fórmula 1: paradas, pneus, ritmo e undercuts, mais resultado de cada corrida e a disputa da temporada, com dados reais da OpenF1.**

Projeto de portfólio em Python e dados. Da coleta na API ao painel, passando por banco e análise.

[**Como executar**](#como-executar) · [**Coletar corridas reais**](#coletar-corridas-reais) · [**Decisões e limites**](#decisões-e-limites)

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-3F4F75?logo=plotly&logoColor=white)
![OpenF1](https://img.shields.io/badge/dados-OpenF1-E10600)
![testes](https://img.shields.io/badge/testes-36%20passando-0A9EDC?logo=pytest&logoColor=white)
[![CI](https://github.com/LuanCHR/f1-estrategia/actions/workflows/tests.yml/badge.svg)](https://github.com/LuanCHR/f1-estrategia/actions)
![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-green)

</div>

![Corrida: pódio e resultado](docs/screenshots/corrida.png)

*A tela da corrida: nome do Grande Prêmio, pódio e resultado completo no formato da tabela oficial.*

## Sumário

- [Sobre o projeto](#sobre-o-projeto)
- [Perguntas que o painel responde](#perguntas-que-o-painel-responde)
- [As telas](#as-telas)
- [Como funciona](#como-funciona)
- [Como executar](#como-executar)
- [Personalizar com logos, fotos e fonte](#personalizar-com-logos-fotos-e-fonte)
- [Decisões e limites](#decisões-e-limites)
- [Testes](#testes)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Autor](#autor)
- [Licença e aviso](#licença-e-aviso)

## Sobre o projeto

Eu queria um projeto de dados que fosse além de um gráfico bonito: baixar dados reais de uma API pública, guardar em um banco, analisar com pandas e mostrar o resultado de um jeito que quem gosta de F1 entenda de relance. O painel responde perguntas de corrida (quem parou quando, quem tinha ritmo para terminar mais à frente, se o undercut funcionou) e também acompanha a temporada: líder do campeonato, construtores e comparação entre pilotos.

O que aprendi e pratiquei aqui: consumir uma API com limites de uso, normalizar dados sujos, separar a análise (funções puras, testáveis) da interface, escrever testes sem depender de rede e ser honesto sobre o que uma análise simples consegue e não consegue afirmar.

## Perguntas que o painel responde

| Pergunta | Como respondo |
|---|---|
| Quem fez quantas paradas, e com quais pneus? | Gráfico de stints por piloto, na ordem de chegada |
| Quem ganhou e quem perdeu posições? | Gráfico da largada à chegada, uma linha por piloto |
| Quem era mais rápido do que a posição final mostra? | Ritmo mediano das voltas limpas, com a diferença para o mais rápido |
| Quanto cada pneu perde por volta? | Reta ajustada ao tempo de volta contra a idade do pneu, já descontando o combustível, mostrada em um cartão por composto |
| Como a corrida foi se movendo? | Posição volta a volta, com um piloto em destaque e as paradas marcadas |
| O undercut funcionou? | Lista das tentativas e do resultado de cada uma |

## As telas

### Corrida

Cabeçalho com o nome do Grande Prêmio, o traçado da pista e a bandeira do país; pódio com 2º, 1º e 3º; resultado completo (posição, número, piloto, equipe, voltas, tempo ou diferença e pontos), com a volta mais rápida marcada. Abaixo, as análises de estratégia.

![Estratégia de pneus](docs/screenshots/estrategia.png)

*Cada barra é um stint, com a cor do composto e o número de voltas. A faixa escura é o safety car.*

![Da largada à chegada](docs/screenshots/largada.png)

*Cada linha liga a posição de largada à de chegada, na cor da equipe. As linhas grossas são de quem ganhou ou perdeu três posições ou mais.*

![Quem foi mais rápido](docs/screenshots/ritmo.png)

*Diferença de ritmo para o piloto mais rápido, calculada com a mediana das voltas limpas.*

![Desgaste dos pneus](docs/screenshots/pneus.png)

![Posição volta a volta e undercuts](docs/screenshots/posicoes.png)

### Temporada

O líder do campeonato, ou o piloto que você escolher, com pontos, vitórias, pódios, abandonos e chegada média; pontos acumulados rodada a rodada; comparação lado a lado entre dois pilotos, com quem está melhor em cada métrica; corrida a corrida e classificação.

![Temporada](docs/screenshots/temporada.png)

### Equipes

Líder dos construtores com o logo, pontos acumulados por equipe e a classificação com os pilotos de cada uma.

![Equipes](docs/screenshots/equipes.png)

## Como funciona

```
OpenF1 ou FastF1 ──► f1/collect.py ──► data/f1.db (SQLite) ──► f1/analysis.py ──► dashboard/app.py
     (baixa)          (normaliza)        races, results, laps     (pandas, puro)     (Streamlit + Plotly)
```

- **Coleta** (`f1/collect.py`, `f1/openf1.py`): baixa a corrida, converte os tempos para segundos, calcula o número do stint e grava no banco. A fonte padrão é a OpenF1, gratuita e sem conta; a FastF1 é opcional. Uma corrida com erro não derruba as outras.
- **Análise** (`f1/analysis.py`): funções puras sobre DataFrames, sem banco nem interface, o que facilita testar.
- **Painel** (`dashboard/`): lê o banco e mostra a corrida, a temporada e as equipes. Sem corridas no banco, ele explica como coletar.

## Como executar

Requer **Python 3.11 ou superior**.

```bash
git clone https://github.com/LuanCHR/f1-estrategia.git
cd f1-estrategia
python -m venv .venv
source .venv/bin/activate        # Windows (PowerShell): .venv\Scripts\activate
pip install -r requirements.txt
streamlit run dashboard/app.py
```

O repositório traz o banco `data/f1.db` com as corridas já coletadas, então o painel abre direto. Para atualizar ou baixar outra temporada, veja a próxima seção.

### Coletar corridas reais

```bash
python -m f1.collect --season 2026 --rounds all      # temporada inteira
python -m f1.collect --season 2026 --rounds 1-3      # rodadas 1 a 3
```

A fonte padrão é a **OpenF1**, que não pede conta nem assinatura para dados históricos (de 2023 em diante) e não exige nada além do `requirements.txt`. Cada corrida faz alguns pedidos à API e leva em torno de um minuto. Corridas já salvas são puladas (use `--force` para baixar de novo), então dá para interromper e continuar depois.

Para usar a FastF1 no lugar, instale `requirements-collect.txt` e rode com `--source fastf1`. Nas versões recentes ela pode pedir login em uma conta da F1.

Depois de coletar, `streamlit run dashboard/app.py` passa a mostrar as corridas do banco, com uma lista para escolher.

Se o banco foi criado por uma versão anterior, falta o país, o número, o tempo e os pontos de sprint. Para completar sem baixar as voltas de novo:

```bash
python -m f1.collect --season 2026 --meta
```

## Personalizar com logos, fotos e fonte

Os emblemas das equipes são discos na cor da equipe com a inicial, e o texto usa a fonte Titillium Web, porque não distribuo logotipos, fotos nem fontes que não são meus. A bandeira de cada piloto vem de uma lista de nacionalidades por sigla (`DRIVER_FLAG` em `f1/timing.py`); piloto que não está na lista aparece sem bandeira.

Para usar material seu, só colocar os arquivos nas pastas abaixo. O painel usa o que encontrar e funciona sem eles:

| O que | Onde | Nome do arquivo |
|---|---|---|
| Logo da equipe | `dashboard/static/teams/` | nome da equipe em minúsculas e hífens (`ferrari.svg`, `red-bull-racing.png`) |
| Foto do piloto | `dashboard/static/drivers/` | sigla do piloto (`HAM.webp`) |
| Traçado da pista | `dashboard/static/circuits/` | nome da pista (`monza.svg`, `spafrancorchamps.svg`) |
| Fonte | `dashboard/static/fonts/` | `Formula1-Regular.woff2` e `Formula1-Bold.woff2` |

`python -m f1.teams` lista as equipes do seu banco e mostra qual logo falta. Essas pastas estão no `.gitignore`: o que você colocar fica só no seu computador.

## Decisões e limites

- **Volta limpa.** Para falar do ritmo, uso só voltas sem entrada ou saída dos boxes, sem safety car ou bandeira, sem a volta de largada e marcadas como precisas nos dados.
- **Combustível.** O carro fica mais leve a cada volta e isso esconde parte do desgaste do pneu. Desconto 0,05 s por volta, uma estimativa minha (`FUEL_EFFECT` em `f1/analysis.py`). Mudar o valor muda o resultado, e o painel avisa isso.
- **Ritmo contra resultado é um indício.** A mediana das voltas limpas também carrega trânsito e estratégia. Um piloto com ritmo melhor que a posição final pode ter ficado preso atrás de outro.
- **Undercut é uma leitura simples.** Conta como tentativa quando o piloto para antes do rival que estava logo à frente (até 6 voltas antes), e como sucesso se ficou à frente dele duas voltas depois da parada do rival. Não separo outros fatores, como ultrapassagens no caminho, então não é prova de causa.
- **Dados da OpenF1.** A posição ao fim de cada volta vem da sequência de posições da API (a última registrada até o fim da volta), e o safety car vem das mensagens da direção de prova. A primeira volta costuma vir sem tempo e fica de fora das análises de ritmo.
- **Pontos da temporada são uma soma minha.** Somo os pontos das corridas coletadas e, quando coletados, os de sprint (8 a 1). Se faltar uma corrida no banco, ou se a API vier sem os pontos de alguma, o total fica diferente do oficial.
- **Tempos da tabela.** O vencedor mostra o tempo total e os demais a diferença para ele, como a OpenF1 informa; pilotos que abandonaram aparecem como "Abandonou".
- **Testado sem rede.** Os testes da coleta usam respostas simuladas da OpenF1 e da FastF1; a conexão real com as APIs não é testada automaticamente.

## Testes

```bash
pip install -r requirements-dev.txt
pytest
```

| Arquivo | Testes | O que cobre |
|---|---:|---|
| `test_analysis.py` | 9 | Voltas limpas, stints, paradas, undercut (funcionou, não funcionou, casos ignorados), degradação, ritmo, safety car |
| `test_banco.py` | 3 | Dados de teste determinísticos e coerentes, gravação e leitura no banco, corrida inexistente |
| `test_collect.py` | 8 | Normalização dos dados da FastF1, numeração dos stints, metadados, leitura das rodadas |
| `test_openf1.py` | 5 | Calendário, conversão das respostas da OpenF1 (stints, paradas, posições, safety car, resultado), erros e corridas sem dados |
| `test_dashboard.py` | 5 | Painel sem banco, corrida, troca de piloto, tela da temporada e tela das equipes (com um banco temporário de dados sintéticos) |
| `test_temporada.py` | 6 | Textos de tempo e bandeira, colunas novas em bancos antigos, dados extras, classificação e pontos de sprint |
| **Total** | **36** | |

A cada push e pull request, o GitHub Actions roda a suíte em Python 3.11, 3.12 e 3.13.

## Estrutura do projeto

```
f1-estrategia/
├── f1/
│   ├── collect.py          # Linha de comando de coleta e normalização da FastF1
│   ├── openf1.py           # Coleta pela API OpenF1
│   ├── db.py               # Banco SQLite
│   ├── analysis.py         # Análises (funções puras com pandas)
│   ├── season.py           # Classificação e pontos da temporada
│   ├── timing.py           # Textos de tempo e código do país
│   └── teams.py            # Lista as equipes do banco e os logos que faltam
├── dashboard/              # Painel Streamlit (app, gráficos, estilo, fontes)
├── tests/                  # 36 testes (com dados sintéticos em synthetic.py, só para os testes)
├── data/                   # Banco com as corridas coletadas (f1.db)
├── docs/                   # Logotipo e prints deste README
└── .github/workflows/      # Integração contínua
```

## Autor

**Luan Christian**, estudante de Análise e Desenvolvimento de Sistemas.

- GitHub: [github.com/LuanCHR](https://github.com/LuanCHR)
- LinkedIn: [linkedin.com/in/luan-christian-silva](https://www.linkedin.com/in/luan-christian-silva/)

## Licença e aviso

Código sob a licença MIT (veja [LICENSE](LICENSE)). A fonte Titillium Web é distribuída sob a licença SIL OFL (cópia em `dashboard/static/fonts/`). As bandeiras vêm do pacote flag-icons (MIT, cópia em `dashboard/static/flags/`).

Este é um projeto independente, sem ligação com a Formula One group, com as equipes ou com a FIA. F1, Fórmula 1 e os nomes e logotipos das equipes são marcas de seus titulares; o logotipo da F1 no topo está aqui só para identificar o assunto do projeto. Os dados de corridas reais vêm da OpenF1 (e, opcionalmente, da FastF1) e pertencem às suas fontes.

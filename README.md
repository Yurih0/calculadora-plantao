# Calculadora de Plantão

Ferramenta local, com motor em Python, que automatiza a conferência de horas de plantões médicos: compara o horário escalado com o check-in e check-out reais, aplica as regras de atraso, saída antecipada e hora extra, e devolve o valor final com um texto que explica exatamente o que aconteceu.

![Tela da calculadora](imagens/tela.png)

## Contexto

Este projeto nasceu de um processo que observei na rotina de controladoria hospitalar: a conferência dos plantões era feita manualmente, com calculadora, minuto a minuto. Além de lenta, a conta mudava conforme as regras de tolerância e de compensação entre atraso e hora extra, o que abria espaço para erro.

A proposta aqui é padronizar a regra em código, deixar o cálculo testável e gerar uma justificativa pronta para cada resultado.

> Todos os valores, horários e regras deste repositório são **fictícios e configuráveis**. Não há dados reais de médicos, pacientes ou da empresa.

## Funcionalidades

- **Atraso e hora extra:** desconta atrasos e saídas antecipadas, acrescenta entrada antecipada e saída tardia, com compensação entre os dois lados.
- **Somente desconto:** versão para contratos que não pagam hora extra.
- **Valor do minuto:** permite informar o valor do minuto manualmente e descontar o intervalo de almoço da duração do plantão.
- **Horas em minutos:** converte horas e minutos em minutos e calcula o tempo entre dois horários (inclusive virando a meia-noite).
- **Texto explicativo:** descreve a entrada, a saída, os minutos de cada evento, a conta de compensação e o valor final, com botão para copiar.
- **Plantão noturno:** trata plantões que passam da meia-noite (ex.: 19:00 às 07:00).

## Regras de cálculo

O mínimo é configurável (padrão: **15 minutos, inclusive**). Exemplo com plantão de 10 h e R$ 1.200,00 (R$ 2,00 por minuto):

| Situação | Resultado |
|---|---|
| Atraso de 15 min | Desconto de 15 min (R$ 30,00) |
| Atraso de 14 min | Sem desconto (abaixo do mínimo) |
| 20 min de hora extra e 4 min de atraso | 16 min de hora extra (R$ 32,00) |
| 30 min de hora extra e 10 min de atraso | 20 min de hora extra (R$ 40,00) |
| 20 min de hora extra e 10 min de atraso | Saldo de 10 min, abaixo do mínimo: nada é pago |
| 10 min antes da entrada e 16 min após a saída | Só os 16 min contam (10 min não atingem o mínimo) |
| 20 min de atraso e 15 min de saída antecipada | Desconto de 35 min (R$ 70,00) |

Em resumo: cada evento só vale sozinho a partir do mínimo, minutos menores do lado oposto ainda abatem o saldo, e o saldo final também precisa atingir o mínimo (opção que pode ser desligada na tela).

### Exemplo de saída

```
Entrada: chegou 10 min atrasado (abaixo de 15 min, mas abate da hora extra).
Saída: saiu 30 min mais tarde (equivale a R$ 60,00).
Hora extra de 30 min abatida em 10 min de atraso: saldo de 20 min.
Médico chegou 10 min atrasado e saiu 30 min mais tarde (30 min de saída tardia − 10 min de atraso = 20 min de hora extra). Valor adicionado de R$ 40,00.
```

```
Médico chegou 20 min mais cedo (+R$ 40,00) e saiu 40 min mais tarde (+R$ 80,00) (20 min de entrada antecipada + 40 min de saída tardia = 60 min de hora extra). Valor adicionado de R$ 120,00.
```

## Como funciona

```
Navegador (HTML + JavaScript)  ──►  Servidor local (app.py)  ──►  Motor (calculadora_plantao.py)
        só exibe a tela                 API em JSON                  todas as regras de cálculo
```

- **`calculadora_plantao.py`:** motor de regras em Python puro. Não depende de nada além da biblioteca padrão.
- **`app.py`:** servidor HTTP local (`http.server`) que expõe a API e serve a página. Recarrega o motor automaticamente quando o arquivo é alterado.
- **`calculadora_plantao.html`:** interface com abas. O JavaScript só envia os dados e mostra a resposta: nenhuma regra de negócio fica no navegador.

O servidor escuta apenas em `127.0.0.1`, ou seja, só é acessível no próprio computador.

### API

| Método | Rota | Função |
|---|---|---|
| GET | `/api/saude` | Verifica se o motor Python está ativo |
| GET | `/api/testes` | Executa os casos de teste das regras |
| POST | `/api/calcular` | Calcula o plantão e devolve valores e texto |
| POST | `/api/horas-minutos` | Converte horas em minutos e calcula intervalos |

## Como executar

Requisito: **Python 3.10 ou superior**. Sem instalar bibliotecas.

**Windows:** dê dois cliques em `iniciar_calculadora.bat`.

**Qualquer sistema:**

```bash
python app.py
```

O navegador abre em `http://127.0.0.1:8765/`. Para encerrar, use `Ctrl+C` no terminal.

Opções por variável de ambiente: `PLANTAO_PORTA` (porta do servidor) e `PLANTAO_NO_BROWSER=1` (não abre o navegador).

> Abrir o arquivo HTML direto no navegador não funciona: a página precisa do servidor Python para calcular.

## Testes

```bash
python -m unittest -v
```

Os testes cobrem o limite de 15 minutos, a compensação entre atraso e hora extra, o texto gerado, plantões noturnos, o modo somente desconto, o valor do minuto manual, o desconto de almoço e as rotas da API.

## Estrutura

```
calculadora-plantao/
├── app.py
├── calculadora_plantao.py
├── calculadora_plantao.html
├── test_calculadora_plantao.py
├── iniciar_calculadora.bat
├── imagens/
│   └── tela.png
├── .gitignore
└── README.md
```

## Próximos passos

- Importar uma planilha (CSV ou Excel) com vários plantões e gerar o relatório em lote.
- Exportar o resultado em Excel ou PDF.
- Cadastrar regras diferentes por contrato.
- Guardar o histórico de conferências.

## Sobre o desenvolvimento

As regras de negócio, os casos de teste e a validação do comportamento partiram do processo que observei no trabalho. Usei ferramentas de IA (Claude e Antigravity) como apoio na geração e na revisão do código.

## Autor

**Yuri Gabriel Santiago da Silva**
[LinkedIn](https://linkedin.com/in/yuri-gabriel-santiago-dev) · [GitHub](https://github.com/Yurih0)

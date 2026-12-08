# Assistente da Carta de Serviços

![Tela do assistente](docs/tela.png)

Assistente que responde dúvidas sobre serviços públicos (documentos exigidos, prazos, valores, como pedir) usando só os documentos oficiais que eu cadastro. Toda resposta vem com as fontes, ou seja, os trechos dos documentos que sustentam o que ele disse, e quando a resposta não está nos documentos ele diz que não achou em vez de inventar.

Fiz este projeto para aprender RAG (Retrieval-Augmented Generation) e para ter um caso de uso que importa: quem consulta um serviço público precisa de prazo e valor certos, e uma resposta inventada é pior do que nenhuma.

## Como funciona

O modelo de linguagem não sabe nada dos documentos, então a API faz a busca antes de perguntar pra ele:

1. **Cadastro.** O texto do documento é dividido em trechos de uns 800 caracteres (com uma repetição no começo de cada trecho pra não perder o que ficou na divisa). Cada trecho vira um vetor de números (embedding) gerado pelo Gemini e é guardado no PostgreSQL com a extensão pgvector.
2. **Pergunta.** A pergunta do cidadão também vira um vetor, e o banco devolve os 4 trechos mais parecidos (similaridade de cosseno).
3. **Decisão.** Se nenhum trecho passa da nota mínima, a API responde que não achou e **nem chama o modelo**, então ele não tem como inventar.
4. **Resposta.** Se passou, os trechos vão numerados para o Gemini, que responde só com base neles e cita o número de onde tirou cada informação, tipo `[1]`. A API usa esses números para escolher as fontes, tira eles do texto e devolve a resposta junto com os trechos citados.

```
pergunta → vetor → pgvector acha os trechos → nota mínima? → Gemini responde citando [1] [2] → resposta + fontes
                                                   └─ não → "não encontrei nos documentos" (sem chamar o modelo)
```

## Decisões que tomei

- **Citação de fonte em toda resposta.** O front mostra o trecho do documento em cada fonte, dá pra conferir se a resposta bate com o texto.
- **Recusa por nota mínima, antes do modelo.** Pedir "não invente" no prompt ajuda, mas não garante. Cortar antes de chamar o modelo garante.
- **Os trechos são tratados como dados, não como ordens.** O documento é conteúdo que alguém colocou, então o prompt manda o modelo ignorar instruções que aparecerem dentro de um trecho (tem teste pra isso).
- **pgvector em vez de um banco de vetores separado.** Os vetores ficam no mesmo PostgreSQL das conversas e dos documentos. Nos testes, onde o banco é SQLite (sem pgvector), a mesma busca é feita em Python, e um teste confere que as duas dão o mesmo resultado.
- **Pergunta curta junta com a anterior na busca.** "E o prazo?" não diz nada sozinha, então a busca usa a pergunta anterior também.
- **Avaliação com números.** Em vez de "parece que funciona", tem um script que mede quantas perguntas acham o documento certo e quantas perguntas fora do assunto são recusadas.

## Feito com

Python, FastAPI, SQLAlchemy, PostgreSQL com pgvector, API do Gemini (modelo de texto e modelo de embeddings) e um front em HTML, CSS e JS puros.

## Os dados

A pasta `dados_exemplo` tem 6 documentos **inventados** só para testar e demonstrar (prazos, valores e endereços não existem). Para usar de verdade, coloque os documentos oficiais numa pasta `dados` (arquivos `.pdf`, `.md` ou `.txt`, por exemplo a Carta de Serviços do órgão que você quer consultar) e rode o `indexar.py`. Confira sempre o texto com o site oficial antes de mostrar o projeto.

## Como rodar

1. Crie um banco vazio no PostgreSQL **com o pgvector instalado**. O jeito mais fácil no Windows é pelo Docker:
   ```
   docker run -d --name pg-rag -e POSTGRES_PASSWORD=SUA_SENHA -p 5432:5432 pgvector/pgvector:pg16
   ```
   (Também dá com Neon ou Supabase, que já vêm com o pgvector.)
2. Rode `banco/criar_tabelas.sql` nesse banco (pelo pgAdmin)
3. Crie o ambiente virtual e instale as dependências:
   ```
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
4. Pegue uma chave no [Google AI Studio](https://aistudio.google.com/apikey)
5. Copie o `.env.example` para `.env` e preencha. O `GEMINI_MODEL` é o modelo de texto e o `EMBEDDING_MODEL` é o dos vetores, veja os disponíveis na [página de modelos](https://ai.google.dev/gemini-api/docs/models)
6. Coloque os documentos no banco: `python indexar.py dados_exemplo`
7. Rode com `uvicorn main:app --reload`

Com o servidor rodando:

- http://127.0.0.1:8000 abre a consulta do cidadão
- http://127.0.0.1:8000/painel.html abre o painel da equipe (pede a `CHAVE_EQUIPE`): cadastrar e apagar documentos e testar a busca, vendo a nota de cada trecho
- http://127.0.0.1:8000/docs mostra as rotas da API

As rotas de `/documentos` pedem a chave da equipe. No `/docs` é só clicar em Authorize.

Cada conversa ganha uma chave aleatória na primeira resposta (`chave`). Para continuar a conversa ou ver as mensagens dela é preciso mandar essa chave, senão qualquer um poderia ler a conversa dos outros só trocando o número.

## Testes

```
pip install -r requirements-dev.txt
pytest -v
```

Eles também rodam sozinhos no GitHub Actions a cada push.

Os testes não usam o Gemini de verdade nem o seu PostgreSQL: o Gemini é simulado (os vetores de teste são uma contagem de palavras, o que basta para testar a busca) e o banco fica na memória. Eles cobrem o corte dos documentos em trechos, a busca, recusa quando não tem resposta, citações, falhas do Gemini, o documento com ordens escondidas e o próprio script de avaliação. Um teste usa o cliente de verdade do Google com um servidor falso, para conferir o que a API enviaria.

Tem também testes que rodam **contra um PostgreSQL com pgvector de verdade**. Eles ficam desligados por padrão, porque apagam as tabelas. Para ligar, aponte para um banco de teste:

```
$env:TESTE_POSTGRES_URL = "postgresql+psycopg2://postgres:SENHA@localhost:5432/banco_de_teste"
pytest tests/test_postgres.py -v
```

## Avaliação

```
python avaliar.py                  # só a busca
python avaliar.py --respostas      # gera as respostas e confere se têm os fatos esperados
```

O arquivo `avaliacao/perguntas_exemplo.json` tem perguntas com o documento esperado e, quando dá, textos que a resposta precisa conter (por exemplo "5 anos"). Tem também perguntas fora do assunto, que precisam ser recusadas. O script mostra a porcentagem de acertos e lista o que errou, o que ajuda a ajustar a `SIMILARIDADE_MINIMA` e o tamanho dos trechos. Para os documentos reais, escreva as suas próprias perguntas num arquivo novo e use `--arquivo`.

## Próximos passos

- Reescrever a pergunta com o próprio modelo antes da busca (hoje só junto com a anterior quando é curta)
- Combinar a busca por significado com busca por palavra-chave, que acha melhor números e siglas
- Reordenar os trechos achados com um segundo modelo (reranking)
- Guardar a página de cada trecho dos PDFs para citar "página 3"
- Limitar a quantidade de perguntas por minuto

## Licença

MIT

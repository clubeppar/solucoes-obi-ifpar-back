# 💡 Soluções OBI IFPAR - Backend

Projeto desenvolvido pelo **Clube de Programação do IFPAR** (Instituto Federal do Rio Grande do Norte — Campus Parnamirim).

O objetivo do projeto é criar uma plataforma web onde estudantes possam **resolver e testar automaticamente questões da Olimpíada Brasileira de Informática (OBI)**.

A ideia surgiu a partir da necessidade de uma ferramenta que permita aos alunos praticar problemas da OBI e naveguem pela plataforma com facilidade.

Este é o **primeiro projeto oficial do clube**.

## 📍 Objetivo

Criar uma plataforma que permita aos estudantes:

- acessar problemas da OBI
- navegar entre listas, enunciados e páginas de apoio
- enviar códigos como solução
- testar automaticamente as respostas
- visualizar informações de forma clara e organizada
- receber feedback sobre a execução
- utilizar a plataforma como ferramenta de estudo para olimpíadas de programação

Além disso, o projeto também funciona como **um ambiente de aprendizado colaborativo**, permitindo que estudantes participem do desenvolvimento de uma aplicação real.

## 💡 Sobre a OBI

A [**Olimpíada Brasileira de Informática (OBI)**](https://olimpiada.ic.unicamp.br/) é uma competição nacional que busca estimular o estudo de algoritmos, lógica e programação entre estudantes brasileiros.

As provas são compostas por desafios que exigem a implementação de **algoritmos eficientes para resolver problemas computacionais**.

Este projeto busca facilitar o treinamento para a OBI reunindo diversos problemas em uma única plataforma.

## 📚 Tecnologias utilizadas

O projeto utiliza tecnologias modernas de desenvolvimento web.

### Backend

- Python 3.10+
- [FastAPI](https://fastapi.tiangolo.com/) (API), [Pydantic](https://docs.pydantic.dev/) (validação dos dados) e [Uvicorn](https://www.uvicorn.org/) (servidor)

### Documentação

- Gerada automaticamente pelo FastAPI a partir do código: `/docs` e `/redoc`

### Ferramentas

- Git
- Git Flow
- GitHub

## 🔧 Como rodar o backend do projeto

Siga os passos abaixo para executar o projeto localmente.

### 1️⃣ Clonar o repositório

```bash
git clone https://github.com/Clube-de-Programacao-IFPAR/solucoes-obi-ifpar-back.git
cd solucoes-obi-ifpar-back
```

### 2️⃣ Rodar o projeto

Copie o .env e coloque as credenciais
```bash
cp .env.example .env
```

Instale as dependências do Python (de preferência num ambiente virtual):
```bash
python -m venv venv
venv\Scripts\activate        # Windows (no Linux/macOS: source venv/bin/activate)
pip install -r requirements.txt
```

Crie (ou recrie do zero) a lista de questões. Atenção: os anos lidos voltam a constar como não baixados:
```bash
python scripts/get_urls.py             # todos os anos
python scripts/get_urls.py 2025 2024   # só esses anos (os outros continuam como estão)
```

Se você já tem o `questions/answer_urls.json`, use o `update_urls.py` (adiciona só os anos novos). Com `--refresh` ele também raspa de novo os anos que já existem, preenchendo campos novos como o link do PDF da prova, sem perder quais gabaritos já foram baixados:
```bash
python scripts/update_urls.py --refresh          # todos os anos
python scripts/update_urls.py 2025 2024 --refresh  # só esses anos
```

Para páginas da OBI fora do padrão das provas passadas (por exemplo, a página de cadernos de uma prova recente), adicione as questões informando o ano, a fase e o link. Também dá para fazer isso pelo painel admin do site (`/admin`) ou pelo endpoint `POST /admin/add_questions_by_link`:
```bash
python scripts/add_by_link.py 2026 1 https://olimpiada.ic.unicamp.br/resultados/fase1/programacao/cadernos/
```

Cada questão no JSON tem o formato:
```json
"pizzaria": {
  "zip": "/static/extras/obi2025/gabaritos/2025f1pj_pizzaria.zip",
  "downloaded": true,
  "pdf": "https://olimpiada.ic.unicamp.br/static/extras/obi2025/provas/ProvaOBI2025_f1p1.pdf"
}
```
O formato antigo (`[zip, baixado]`) ainda é aceito e é convertido na próxima vez que um script salvar o arquivo.

Baixe os gabaritos de todas as questões (opcional - necessário apenas se for usar a função de submissão):
```bash
python scripts/download_answers.py             # todos os anos
python scripts/download_answers.py 2025 2024   # só esses anos
```
Ou baixe e extraia cada gabarito manualmente para a pasta ```questions/answers/<nome_do_zip>```.

Inicie o servidor (o `--reload` reinicia sozinho a cada arquivo salvo):
```bash
uvicorn app:app --reload --port 5000
```

O backend estará disponível em `http://127.0.0.1:5000` (a porta que o frontend usa em desenvolvimento) e a documentação interativa em `http://127.0.0.1:5000/docs`.

### Em produção

O `build.sh` instala as dependências e baixa as questões e os gabaritos que o site terá:
- os anos de `OBI_DEFAULT_YEARS` (separados por vírgula), lidos das provas passadas;
- a edição atual (2026), que ainda não está nas provas passadas, pelos links listados no próprio `build.sh`. Quando ela passar para as provas passadas, tire-a do script e coloque o ano em `OBI_DEFAULT_YEARS`.

No Render:
- **Build Command:** `bash build.sh`
- **Start Command:** `uvicorn app:app --host 0.0.0.0 --port $PORT`

O que o build baixa faz parte do deploy. O que o painel admin baixa depois some quando o servidor reinicia ou recebe um novo deploy: para mudar as questões de vez, altere `OBI_DEFAULT_YEARS` (ou o `build.sh`) e faça um novo deploy.

Use o Uvicorn com **um único processo** (o padrão):
```bash
uvicorn app:app --host 0.0.0.0 --port $PORT
```
O servidor precisa ter instalados os compiladores das linguagens aceitas: `gcc`, `g++`, `javac`/`java` (JDK) e `node`.

As operações do painel admin (atualizar questões, baixar gabaritos...) podem levar minutos e rodam em segundo plano, numa thread: a requisição responde na hora com a tarefa criada, e o painel consulta o andamento em `GET /admin/jobs/<id>`. O estado das tarefas fica na memória do processo, por isso deve haver um só processo (com mais de um, cada um teria as suas tarefas). Enquanto uma tarefa roda, o site continua atendendo normalmente. Se o servidor reiniciar no meio de uma tarefa, ela se perde, mas o que já foi salvo continua salvo: basta rodá-la de novo.

## Documentação

A documentação da API é gerada automaticamente pelo FastAPI a partir do código (rotas, DTOs e docstrings), então está sempre atualizada. Com o servidor rodando, acesse:

- `http://127.0.0.1:5000/docs`: interativa (Swagger UI), dá para testar cada rota pelo navegador. Para as rotas de admin, faça o login em `POST /admin/login`, copie o `token` e clique em **Authorize**.
- `http://127.0.0.1:5000/redoc`: em formato de leitura.

### Estrutura do projeto

```text
app.py          # cria a aplicação FastAPI (CORS, erros, rotas)
config.py       # variáveis de ambiente (.env), lidas num lugar só
routes/         # rotas (APIRouter): recebem a requisição e chamam os services
dtos/           # formatos e validação dos dados de entrada (Pydantic)
services/       # regras de negócio, sem nada do framework (juiz, navegação, admin, tarefas)
errors/         # erros da API e o formato das respostas de erro ({"message": ...})
scripts/        # raspagem do site da OBI e download dos gabaritos (também rodam pela linha de comando)
questions/      # dados gerados pelos scripts: answer_urls.json e answers/ (fora do git)
```

## 👥 Contribuição

Este é um projeto **aberto aos estudantes do Clube de Programação do IFPAR**.

Os participantes podem contribuir de diversas formas:

- desenvolvimento frontend
- desenvolvimento backend
- design de interface
- testes
- revisão de código
- organização do projeto

Mesmo quem ainda está aprendendo pode participar acompanhando o desenvolvimento e contribuindo gradualmente.

## ⚙️ Status do projeto

MVP finalizado. Primeira versão entregue. Aos poucos são desenvolvidas mais recursos.

Este repositório contém o código da aplicação do backend que está sendo construída colaborativamente pelos membros do clube.

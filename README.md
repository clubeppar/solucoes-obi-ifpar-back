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

- Python
- Flask

### Documentação

- Sphinx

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

Instale as dependências do Python:
```bash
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

Inicie o servidor Flask:
```bash
flask --app app.py run
```

O backend estará disponível em:
```bash
http://127.0.0.1:5000
```

### Em produção

Use o gunicorn com **um único processo** e algumas threads:
```bash
gunicorn app:app --workers 1 --threads 4
```
As operações do painel admin (atualizar questões, baixar gabaritos...) podem levar minutos e rodam em segundo plano, numa thread: a requisição responde na hora com a tarefa criada, e o painel consulta o andamento em `GET /admin/jobs/<id>`. O estado das tarefas fica na memória do processo, por isso deve haver um só processo (com mais de um, cada um teria as suas tarefas). As threads permitem que o site continue atendendo enquanto uma tarefa roda. Se o servidor reiniciar no meio de uma tarefa, ela se perde, mas o que já foi salvo continua salvo: basta rodá-la de novo.

## Documentação

Você pode acessar a documentação oficial compilando ela com os dados do proprio.

### Compilar a documentação
1. Baixe as dependências do Sphinx em `docs/requirements.txt` (deve ter as dependências do projeto já instaladas também):
```bash
pip install -r docs/requirements.txt
```

2. Rode o comando ``rm -r docs/build/html && sphinx-build docs/source/ docs/build/html``:
```bash
rm -r docs/build/html && sphinx-build docs/source/ docs/build/html
```

3. A documentação estara disponível em `docs/build/html/`, use seu navegador preferido para acessar o arquivo `docs/build/html/index.html`.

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

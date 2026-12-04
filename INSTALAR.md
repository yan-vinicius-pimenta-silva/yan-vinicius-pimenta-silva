# Instalar o perfil dinâmico

1. No repositório público `yan-vinicius-pimenta-silva/yan-vinicius-pimenta-silva`, coloque o conteúdo do ZIP na raiz, incluindo a pasta oculta `.github`. Integre os arquivos à branch padrão. Se você já tem o workflow `metrics.yml` do painel anterior, substitua-o pelo que veio no ZIP.
2. Abra **Actions → Atualizar painel do perfil → Run workflow** para rodar a primeira vez. Depois, o GitHub agenda a atualização a cada quatro horas. O workflow usa o token interno do GitHub Actions com permissão de escrita no repositório. A branch padrão precisa aceitar o push desse workflow.
3. Para mudar o layout textual ou os links, edite `profile.md`. Para trocar a bio captada, edite seu perfil do GitHub. O gerador publica o README e as versões desktop e mobile do painel quando algum desses arquivos muda.

## O que entra no painel

- Nome, bio, ano de criação da conta, seguidores e contagem de repositórios públicos.
- Repositórios próprios mais novos pela data de criação e mais ativos pela data do último push, excluindo forks, arquivados e o repositório do perfil. A tabela do README traz links, descrições, linguagens e estrelas dos repositórios novos.
- Histograma de commits atribuídos à conta nas branches padrão dos seus repositórios públicos próprios sem forks nos últimos 365 dias. Commits fora desse escopo podem aparecer no calendário público de contribuições, que segue os critérios e as preferências de visibilidade do GitHub.
- Distribuição de linguagens pelos bytes reportados pelo GitHub para repositórios públicos próprios sem forks. As linguagens novas aparecem na próxima atualização quando já tiverem sido detectadas pelo GitHub.

## Rodar localmente

Na raiz, execute `python3 update_metrics.py` com Python 3.10 ou superior. Em uma consulta autenticada, o script lê `GH_TOKEN` do ambiente. Com `--cache arquivo.json` ele gera a saída offline. Com `--write-cache arquivo.json` ele também salva os dados usados na geração. A visualização incluída no pacote foi gerada com uma captura existente.

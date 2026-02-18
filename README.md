# LiteMc downloads (Login + Admin + Downloads)

## O que tem
- Banco de dados SQLite (`site.db`) criado automaticamente na primeira execução
- Login + Criar conta (Flask-Login)
- Usuário comum: **apenas baixar**
- Admin: **upload/apagar arquivos** + **gerenciar usuários** (toggle admin, reset senha, apagar)

## Credenciais admin padrão
- user: `admin`
- senha: `admin123`
> Troque assim que entrar (vá no painel Admin e use "Reset" no seu usuário).

## Rodar no PC (Windows)
- Execute `run.bat`
- Acesse: http://localhost:5000

## Rodar no Termux (Android)
- `bash run_termux.sh`
- Acesse: http://localhost:5000

## Upload de arquivos
- Pelo painel Admin em `/admin`
- Ou manualmente em `static/downloads/`

## Segurança (dicas rápidas)
- Em produção, defina `SECRET_KEY` forte via variável de ambiente.
- Se for publicar na internet, use um servidor WSGI (gunicorn/uvicorn) e reverse proxy (Nginx).

## Trocar senha (usuário comum)
- Depois de logar, clique no seu nome no topo e selecione **Trocar senha**.
- URL direta: `/trocar-senha`

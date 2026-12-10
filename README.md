# Ebooks Store
Uma loja virtual de Ebooks Digitais chamada: Ebooks Company

# Catálogo de ebooks

- Página inicial: `/EbooksPages/`
- Catálogo: `/ebooks/`
- Detalhe de um ebook: `/ebooks/<slug>/`
- Gerenciamento de ebooks (somente superusuário): `/ebooks/gerenciar/`
- Perfil do usuário (requer login): `/users/profile/`
- Carrinho (requer login): `/shopping/cart/`
- Favoritos (requer login): `/shopping/favorites/`
- Administração: `/admin/`

O superusuário também pode cadastrar e gerenciar ebooks pelo menu do usuário,
em **Gerenciar produtos**. A tela permite criar, editar, publicar e excluir
títulos. A capa é opcional; quando não informada, o site usa a ilustração
padrão. O Django Admin continua disponível para administração completa do
projeto.

Ao configurar o projeto em outro ambiente, aplique as migrações com
`python manage.py migrate`.

## Perfil do usuário e carga inicial de ebooks

O perfil permite atualizar nome, sobrenome, e-mail, telefone, CPF opcional e
endereço de entrega. Para criar a tabela do perfil em um ambiente novo, aplique
as migrações:

```shell
python manage.py migrate
```

Para cadastrar os ebooks de demonstração no banco SQLite do projeto, execute:

```shell
python scripts/add_ebooks.py
```

A carga usa o slug para atualizar os ebooks existentes, então pode ser
executada novamente sem criar registros duplicados.

Carrinho e favoritos são vinculados à conta autenticada. Para ativá-los em uma
instalação nova, aplique as migrações com `python manage.py migrate`. O checkout
e o processamento de pagamentos ainda não fazem parte do projeto.

# Link com Comandos Salvos para Executar !

https://dontpad.com/UBW

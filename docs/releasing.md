# Publicação de versões

O PrintShot segue [Versionamento Semântico](https://semver.org/lang/pt-BR/):
`MAJOR.MINOR.PATCH`.

- **PATCH** (`0.1.0` → `0.1.1`): correções de bugs.
- **MINOR** (`0.1.0` → `0.2.0`): novas funções compatíveis.
- **MAJOR** (`0.1.0` → `1.0.0`): mudanças incompatíveis ou primeira versão estável.

## Checklist de nova versão

- [ ] Atualizar `__version__` em `src/printshot/__init__.py`.
- [ ] Atualizar `version` em `pyproject.toml`.
- [ ] Adicionar um `<release>` em `data/io.github.marcus.PrintShot.metainfo.xml` com versão, data e notas.
- [ ] Atualizar as notas de versão exibidas em **Sobre** (se necessário).
- [ ] Atualizar a badge de versão no `README.md`.
- [ ] Rodar lint, tipos e testes:

  ~~~bash
  uv run --no-sync ruff check .
  uv run --no-sync ty check src
  uv run --no-sync pytest
  ~~~

- [ ] Compilar o Flatpak e testar: captura, anotação, copiar/salvar, bandeja (menu, idiomas, sobre) e atalhos.
- [ ] Commit, tag e push:

  ~~~bash
  git add -A
  git commit -m "Release vX.Y.Z"
  git tag vX.Y.Z
  git push origin main --tags
  ~~~

- [ ] A Release é criada automaticamente pelo workflow
  `.github/workflows/release.yml` ao receber a tag `v*.*.*`: ele roda o
  CI completo, confere se a versão da tag bate com `pyproject.toml`,
  `src/printshot/__init__.py` e o `<release>` do metainfo, monta o
  bundle `printshot-vX.Y.Z.flatpak` e publica a Release no GitHub com
  notas geradas a partir dos commits. Pré-requisito único no GitHub:
  **Settings → Actions → General → Workflow permissions = Read and
  write permissions** (nenhum secret é necessário).
- [ ] Publicar/atualizar no Flathub (PR no repositório `flathub/flathub` com o manifesto) — esse passo continua manual.

## Antes de publicar

- Confirme que não há segredos no repositório (Client IDs do Imgur ficam na configuração do usuário, nunca no código).
- Teste uma instalação limpa (`flatpak uninstall` + recompilar).
- Verifique o README e as capturas de tela se houver mudanças visuais.

## Referências

- [Compilação e atualizações](building.md)
- [Contribuição](../CONTRIBUTING.md)

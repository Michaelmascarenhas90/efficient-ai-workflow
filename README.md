# Efficient AI Workflow

Plugin com diretrizes práticas para manter o trabalho técnico objetivo, reduzir contexto desnecessário e validar cada mudança de acordo com o risco. Inclui uma skill e um conversor de PDF para texto limpo.

## O que ele orienta

- pesquisar antes de abrir arquivos extensos;
- limitar logs e leituras ao trecho necessário;
- executar testes em etapas, começando pelo escopo alterado;
- devolver o controle quando um processo externo puder continuar sozinho;
- comparar resultados visuais com uma matriz pequena e controlada;
- converter PDFs para texto antes de analisar seu conteúdo.

## Estrutura

```text
plugin.json
skills/
└── efficient-ai-workflow/
    ├── SKILL.md
    ├── agents/openai.yaml
    └── scripts/pdf_to_clean_text.py
```

## Conversão de PDF

O conversor usa `pdftotext` para documentos com camada de texto. Quando a extração não é legível, pode usar OCR automaticamente se `pdftoppm` e `tesseract` estiverem disponíveis.

```bash
python3 skills/efficient-ai-workflow/scripts/pdf_to_clean_text.py \
  documento.pdf \
  --output documento.txt
```

Para desativar o OCR:

```bash
python3 skills/efficient-ai-workflow/scripts/pdf_to_clean_text.py \
  documento.pdf \
  --output documento.txt \
  --ocr never
```

Dependências:

- Python 3.11 ou superior;
- Poppler (`pdftotext` e, para OCR, `pdftoppm`);
- Tesseract, opcional para PDFs digitalizados.

## Desenvolvimento

```bash
python3 scripts/validate_plugin.py
python3 -m unittest discover -s tests -v
```

## Licença

Distribuído sob a licença MIT.

# AiToS

`aitos` scores a resume against a job description with a local Ollama model.
It can also write a tailored CV from numbered example pairs.

Compare one resume or CV with one job description. The report is printed and saved in the working directory:

```bash
aitos analyze my_cv.docx job_desc.txt
```

Write a tailored CV from `cvN` and `jobN` pairs in a directory:

```bash
aitos generate . job_desc.txt
```

Show the directories and URLs the CLI will use:

```bash
aitos config
```

Check Ollama and Tika, and write the CLI env file:

```bash
aitos setup
```

Run the API after installing the server extra. `db create` asks, then makes the database the first time. `--yes` accepts that question. `db upgrade` applies a later schema change:

```bash
pip install 'aitos[server]'
aitos db create
aitos serve
```

See the [GitHub repository](https://github.com/orbingol/aitos) for documentation about flags, exit codes, and configuration directives.

## Containers

The Docker Compose stack is in the repository at <https://github.com/orbingol/aitos>.

## License

MIT

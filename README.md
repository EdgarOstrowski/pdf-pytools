# pdf-pytools
A CLI tool for performing basic PDF manipulations.

## Installation

```bash
pip install -e .
```

## Usage

### Merge PDFs

Combine multiple PDF files into one:

```bash
pdf-pytools merge file1.pdf file2.pdf file3.pdf -o output.pdf
```

### Split a PDF

Split after a given 1-based page number. That page is the last page in the
first part. For example:

```bash
pdf-pytools split input.pdf --after 5 -o results/output.pdf
```

The output files are `results/part1_output.pdf` and `results/part2_output.pdf`.
The output directory must already exist.

### Remove Password

Decrypt a password-protected PDF:

```bash
pdf-pytools decrypt locked.pdf --password mypassword -o unlocked.pdf
```

Existing outputs are not overwritten unless `--force` is supplied. Input files
are never overwritten, even with `--force`.

Only one action can be specified at a time. Use `pdf-pytools --help` or
`pdf-pytools <command> --help` for command options.

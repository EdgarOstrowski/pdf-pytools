import os
import subprocess
import sys
from pathlib import Path

import PyPDF2
import pytest


SCRIPT = Path(__file__).with_name('pdf_pytools.py')


@pytest.fixture
def input_pdf(tmp_path):
    input_pdf = tmp_path / 'input.pdf'
    writer = PyPDF2.PdfWriter()
    for width in (100, 200, 300):
        writer.add_blank_page(width=width, height=100)
    with input_pdf.open('wb') as file:
        writer.write(file)
    return input_pdf


def run_cli(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *(str(arg) for arg in args)],
        capture_output=True, text=True,
    )


def test_merge_and_decrypt_subcommands(tmp_path, input_pdf):
    merged = tmp_path / 'merged.pdf'
    result = run_cli('merge', input_pdf, input_pdf, '-o', merged)
    assert result.returncode == 0, result.stderr
    assert len(PyPDF2.PdfReader(merged).pages) == 6

    encrypted = tmp_path / 'encrypted.pdf'
    writer = PyPDF2.PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.encrypt('password')
    with encrypted.open('wb') as file:
        writer.write(file)
    output = tmp_path / 'decrypted.pdf'
    result = run_cli('decrypt', encrypted, '--password', 'password', '-o', output)
    assert result.returncode == 0, result.stderr
    assert not PyPDF2.PdfReader(output).is_encrypted


def test_split_output_directory_and_boundary(tmp_path, input_pdf):
    results = tmp_path / 'results'
    results.mkdir()
    result = run_cli('split', input_pdf, '--after', 2, '-o', results / 'out.pdf')
    assert result.returncode == 0, result.stderr
    first = PyPDF2.PdfReader(results / 'part1_out.pdf')
    second = PyPDF2.PdfReader(results / 'part2_out.pdf')
    assert [int(page.mediabox.width) for page in first.pages] == [100, 200]
    assert [int(page.mediabox.width) for page in second.pages] == [300]


@pytest.mark.parametrize(
    'command',
    [
        ('input', '-m'),
        ('input', '-s', 1),
        ('input', '-d', 'password'),
        ('merge', 'input', '--after', 1),
    ],
)
def test_legacy_and_conflicting_actions_are_rejected(tmp_path, input_pdf, command):
    output = tmp_path / 'out.pdf'
    args = tuple(input_pdf if arg == 'input' else arg for arg in command)
    result = run_cli(*args, '-o', output)
    assert result.returncode != 0
    assert not output.exists()


@pytest.mark.parametrize(
    ('action', 'extra_args'),
    [
        ('merge', ()),
        ('decrypt', ('--password', 'unused')),
    ],
)
def test_existing_outputs_require_force_for_merge_and_decrypt(
    tmp_path, input_pdf, action, extra_args
):
    output = tmp_path / 'out.pdf'
    output.write_bytes(b'original')
    command = (action, input_pdf, *extra_args)
    result = run_cli(*command, '-o', output)
    assert result.returncode != 0
    assert output.read_bytes() == b'original'

    result = run_cli(*command, '-o', output, '--force')
    assert result.returncode == 0, result.stderr
    assert len(PyPDF2.PdfReader(output).pages) == 3


def test_existing_split_outputs_require_force(tmp_path, input_pdf):
    output = tmp_path / 'out.pdf'
    first = tmp_path / 'part1_out.pdf'
    second = tmp_path / 'part2_out.pdf'
    second.write_bytes(b'original')

    result = run_cli('split', input_pdf, '--after', 1, '-o', output)
    assert result.returncode != 0
    assert not first.exists()
    assert second.read_bytes() == b'original'

    result = run_cli('split', input_pdf, '--after', 1, '-o', output, '--force')
    assert result.returncode == 0, result.stderr
    assert len(PyPDF2.PdfReader(first).pages) == 1
    assert len(PyPDF2.PdfReader(second).pages) == 2


def test_force_never_overwrites_input(tmp_path, input_pdf):
    original = input_pdf.read_bytes()
    for command in (
        ('merge', input_pdf, '-o', input_pdf),
        ('decrypt', input_pdf, '--password', 'unused', '-o', input_pdf),
    ):
        result = run_cli(*command, '--force')
        assert result.returncode != 0
        assert 'overwrite an input file' in result.stderr
        assert input_pdf.read_bytes() == original

    split_input = tmp_path / 'part1_unused.pdf'
    split_input.write_bytes(original)
    result = run_cli(
        'split', split_input, '--after', 1, '-o', tmp_path / 'unused.pdf', '--force'
    )
    assert result.returncode != 0
    assert 'overwrite an input file' in result.stderr
    assert input_pdf.read_bytes() == original
    assert split_input.read_bytes() == original
    assert not (tmp_path / 'part2_unused.pdf').exists()


def test_force_rejects_hard_link_to_input(tmp_path, input_pdf):
    alias = tmp_path / 'alias.pdf'
    os.link(input_pdf, alias)
    original = input_pdf.read_bytes()
    result = run_cli('merge', input_pdf, '-o', alias, '--force')
    assert result.returncode != 0
    assert 'overwrite an input file' in result.stderr
    assert input_pdf.read_bytes() == original


def test_force_rejects_split_outputs_linked_to_each_other(tmp_path, input_pdf):
    first = tmp_path / 'part1_out.pdf'
    second = tmp_path / 'part2_out.pdf'
    first.write_bytes(b'original')
    os.link(first, second)
    result = run_cli(
        'split', input_pdf, '--after', 1, '-o', tmp_path / 'out.pdf', '--force'
    )
    assert result.returncode != 0
    assert 'output files refer to the same file' in result.stderr
    assert first.read_bytes() == b'original'
    assert second.read_bytes() == b'original'

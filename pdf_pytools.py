import argparse
import os
import sys
from pathlib import Path

import PyPDF2


def _validate_input_files(pdf_files):
    """Raise SystemExit if any input file does not exist."""
    for f in pdf_files:
        if not os.path.isfile(f):
            sys.exit(f"Error: file not found: {f}")


def _validate_output_files(pdf_files, output_files, force):
    for index, output in enumerate(output_files):
        for previous in output_files[:index]:
            same_path = os.path.normcase(os.path.realpath(output)) == os.path.normcase(
                os.path.realpath(previous)
            )
            if same_path or (
                os.path.exists(output) and os.path.exists(previous)
                and os.path.samefile(output, previous)
            ):
                sys.exit(f"Error: output files refer to the same file: {previous}, {output}")
        for pdf in pdf_files:
            same_path = os.path.normcase(os.path.realpath(output)) == os.path.normcase(
                os.path.realpath(pdf)
            )
            if same_path or (
                os.path.exists(output) and os.path.samefile(output, pdf)
            ):
                sys.exit(f"Error: output file would overwrite an input file: {output}")
        if os.path.lexists(output) and not force:
            sys.exit(f"Error: output file already exists: {output} (use --force to overwrite)")


def merge_pdf_files(pdf_files, output_file, force=False):
    if not pdf_files:
        sys.exit("Error: at least one input PDF file is required for merging.")
    _validate_input_files(pdf_files)
    _validate_output_files(pdf_files, [output_file], force)

    merger = PyPDF2.PdfWriter()
    try:
        for pdf in pdf_files:
            merger.append(pdf)
        with open(output_file, 'wb' if force else 'xb') as f:
            merger.write(f)
    finally:
        merger.close()


def split_pdf_files(pdf_file, output_file, split_page, force=False):
    _validate_input_files([pdf_file])
    output = Path(output_file)
    if not output.name:
        sys.exit("Error: output must be a file name.")
    outputs = [output.with_name(f'part{i}_{output.name}') for i in (1, 2)]
    _validate_output_files([pdf_file], outputs, force)

    with open(pdf_file, 'rb') as infile:
        reader = PyPDF2.PdfReader(infile)
        total_pages = len(reader.pages)

        if split_page < 1 or split_page >= total_pages:
            sys.exit(
                f"Error: split page must be between 1 and {total_pages - 1} "
                f"(the PDF has {total_pages} pages)."
            )

        writer1 = PyPDF2.PdfWriter()
        writer2 = PyPDF2.PdfWriter()

        for i in range(split_page):
            writer1.add_page(reader.pages[i])
        for i in range(split_page, total_pages):
            writer2.add_page(reader.pages[i])

        with open(outputs[0], 'wb' if force else 'xb') as outfile1:
            writer1.write(outfile1)
        with open(outputs[1], 'wb' if force else 'xb') as outfile2:
            writer2.write(outfile2)


def remove_password(pdf_file, output_file, password, force=False):
    _validate_input_files([pdf_file])
    _validate_output_files([pdf_file], [output_file], force)

    with open(pdf_file, 'rb') as infile:
        reader = PyPDF2.PdfReader(infile)

        if reader.is_encrypted:
            result = reader.decrypt(password)
            if result == PyPDF2.PasswordType.NOT_DECRYPTED:
                sys.exit("Error: incorrect password or unsupported encryption.")

        writer = PyPDF2.PdfWriter()
        for page in reader.pages:
            writer.add_page(page)

        with open(output_file, 'wb' if force else 'xb') as f:
            writer.write(f)


def build_parser():
    parser = argparse.ArgumentParser(description='Merge, split, or decrypt PDF files.')
    subparsers = parser.add_subparsers(dest='action', required=True)

    merge = subparsers.add_parser('merge', help='Merge PDF files')
    merge.add_argument('pdf_files', nargs='+', help='Input PDF file(s)')

    split = subparsers.add_parser(
        'split', help='Split a PDF into two files',
        description='Split after page N (1-based), keeping page N in the first part. '
                    'Outputs are part1_<output> and part2_<output> in the output directory.',
    )
    split.add_argument('pdf_files', nargs=1, help='Input PDF file')
    split.add_argument('--after', dest='split', required=True, type=int,
                       help='Last page in the first part (1-based)')

    decrypt = subparsers.add_parser('decrypt', help='Remove PDF password protection')
    decrypt.add_argument('pdf_files', nargs=1, help='Input PDF file')
    decrypt.add_argument('--password', dest='decrypt', required=True,
                         help='Password for the input PDF')

    for action_parser in (merge, split, decrypt):
        action_parser.add_argument('-o', '--output', required=True, help='Output PDF file name')
        action_parser.add_argument('--force', action='store_true',
                                   help='Overwrite existing output files')
    return parser


def main():
    args = build_parser().parse_args()

    if args.action == 'merge':
        merge_pdf_files(args.pdf_files, args.output, args.force)
    elif args.action == 'split':
        split_pdf_files(args.pdf_files[0], args.output, args.split, args.force)
    elif args.action == 'decrypt':
        remove_password(args.pdf_files[0], args.output, args.decrypt, args.force)


if __name__ == '__main__':
    main()

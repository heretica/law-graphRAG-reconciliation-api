#!/usr/bin/env python3
"""
Process Cahiers de doléances from the Grand Débat National.

This script processes .txt files SEQUENTIALLY to avoid flooding the GPT API.
Each file is processed one at a time, but contributions within each file
are processed in PARALLEL for efficiency.

Usage:
    # Process all .txt files in the raw_data directory
    python process_grand_debat.py

    # Process with custom paths
    python process_grand_debat.py --input /path/to/raw_data --output /path/to/index

    # Process a single file
    python process_grand_debat.py --single-file /path/to/cahier.txt

    # Resume from a specific file (skip already processed)
    python process_grand_debat.py --resume-from "Cahier-de-doleances-de-Rochefort"

    # Query an existing index
    python process_grand_debat.py --query-only --query "Quelles sont les doléances fiscales?"
"""

import os
import sys
import time
import asyncio
import argparse
from pathlib import Path
from datetime import datetime

# Add parent to path if running directly
sys.path.insert(0, str(Path(__file__).parent.parent))

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

from nano_graphrag._utils import logger


def parse_args():
    parser = argparse.ArgumentParser(
        description="Process Cahiers de doléances from the Grand Débat National",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Process all files
  python process_grand_debat.py

  # Process with delay between files (rate limiting)
  python process_grand_debat.py --delay 5

  # Process specific file
  python process_grand_debat.py --single-file ./raw_data/Cahier-de-doleances-dAndilly.txt

  # Query existing index
  python process_grand_debat.py --query-only --query "Quelles reformes fiscales?"
        """
    )

    # Input/Output paths
    parser.add_argument(
        "--input", "-i",
        type=str,
        default="/Users/arthursarazin/Documents/law-graphRAG-reconciliation-api/law_data/raw_data",
        help="Input directory containing .txt files",
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default="/Users/arthursarazin/Documents/law-graphRAG-reconciliation-api/grand_debat_index",
        help="Output directory for the GraphRAG index",
    )

    # Processing options
    parser.add_argument(
        "--pattern",
        type=str,
        default="*.txt",
        help="File pattern to match (default: *.txt)",
    )
    parser.add_argument(
        "--single-file",
        type=str,
        default=None,
        help="Process a single file instead of a directory",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=2.0,
        help="Delay in seconds between processing files (rate limiting, default: 2.0)",
    )
    parser.add_argument(
        "--resume-from",
        type=str,
        default=None,
        help="Resume processing from a file containing this string in its name",
    )
    parser.add_argument(
        "--max-files",
        type=int,
        default=None,
        help="Maximum number of files to process (for testing)",
    )

    # Query options
    parser.add_argument(
        "--query", "-q",
        type=str,
        default=None,
        help="Run a query after processing (or with --query-only)",
    )
    parser.add_argument(
        "--query-only",
        action="store_true",
        help="Only run query on existing index (no processing)",
    )

    # Verbose
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging",
    )

    return parser.parse_args()


async def process_files_sequentially(
    output_base_dir: str,
    files: list,
    delay: float = 2.0,
    resume_from: str = None,
    max_files: int = None,
):
    """
    Process files one by one with delay between each to avoid API flooding.
    Each file gets its own separate GraphRAG index folder.
    """
    from nano_graphrag import GrandDebatRAG
    from nano_graphrag.entity_extraction.grand_debat_module import extract_commune_from_filename
    total_files = len(files)
    processed = 0
    skipped = 0
    errors = 0
    resume_found = resume_from is None  # If no resume, start from beginning

    start_time = datetime.now()

    print(f"\n{'='*60}")
    print(f"Processing {total_files} files sequentially")
    print(f"Delay between files: {delay} seconds")
    if resume_from:
        print(f"Resuming from file containing: {resume_from}")
    if max_files:
        print(f"Max files to process: {max_files}")
    print(f"{'='*60}\n")

    for i, file_path in enumerate(files):
        filename = file_path.name

        # Handle resume
        if not resume_found:
            if resume_from.lower() in filename.lower():
                resume_found = True
                print(f"[RESUME] Found resume point: {filename}")
            else:
                skipped += 1
                print(f"[SKIP] {i+1}/{total_files}: {filename} (before resume point)")
                continue

        # Handle max files
        if max_files and processed >= max_files:
            print(f"\n[STOP] Reached max files limit ({max_files})")
            break

        # Process file - create separate folder for each file
        commune_name = extract_commune_from_filename(filename)
        working_dir = os.path.join(output_base_dir, commune_name.replace(" ", "_"))

        print(f"\n[{i+1}/{total_files}] Processing: {filename}")
        print(f"    Commune: {commune_name}")
        print(f"    Output: {working_dir}")
        print(f"    Started at: {datetime.now().strftime('%H:%M:%S')}")

        try:
            file_start = time.time()

            # Create a new RAG instance for this file with its own folder
            rag = GrandDebatRAG(
                working_dir=working_dir,
                enable_llm_cache=True,
            )
            await rag.process_cahier(str(file_path))
            file_duration = time.time() - file_start

            processed += 1
            print(f"    Completed in: {file_duration:.1f}s")

            # Calculate ETA
            avg_time = (datetime.now() - start_time).total_seconds() / processed
            remaining = total_files - i - 1
            eta_seconds = remaining * avg_time
            eta_minutes = eta_seconds / 60
            print(f"    Progress: {processed}/{total_files} files, ETA: {eta_minutes:.1f} minutes")

        except Exception as e:
            errors += 1
            logger.error(f"Error processing {filename}: {e}")
            print(f"    [ERROR] {type(e).__name__}: {e}")
            continue

        # Delay between files to avoid API flooding
        if i < total_files - 1 and delay > 0:
            print(f"    Waiting {delay}s before next file...")
            await asyncio.sleep(delay)

    # Summary
    duration = (datetime.now() - start_time).total_seconds()
    print(f"\n{'='*60}")
    print(f"Processing Complete!")
    print(f"{'='*60}")
    print(f"  Total files: {total_files}")
    print(f"  Processed: {processed}")
    print(f"  Skipped: {skipped}")
    print(f"  Errors: {errors}")
    print(f"  Duration: {duration/60:.1f} minutes")
    print(f"{'='*60}\n")

    return processed, errors


async def main():
    args = parse_args()

    # Ensure output directory exists
    os.makedirs(args.output, exist_ok=True)

    print(f"\n{'='*60}")
    print("Grand Débat National - Cahiers de Doléances Processor")
    print(f"{'='*60}")
    print(f"Input directory: {args.input}")
    print(f"Output base directory: {args.output}")
    print(f"Each file will have its own subfolder in the output directory")
    print(f"{'='*60}\n")

    # Import here to avoid slow startup for --help
    from nano_graphrag import GrandDebatRAG
    from nano_graphrag.entity_extraction.grand_debat_module import extract_commune_from_filename

    if not args.query_only:
        if args.single_file:
            # Process single file into its own folder
            filename = Path(args.single_file).name
            commune_name = extract_commune_from_filename(filename)
            working_dir = os.path.join(args.output, commune_name.replace(" ", "_"))

            print(f"Processing single file: {args.single_file}")
            print(f"Output directory: {working_dir}")

            rag = GrandDebatRAG(
                working_dir=working_dir,
                enable_llm_cache=True,
            )
            await rag.process_cahier(args.single_file)
            print("Done!")

        else:
            # Get list of files to process
            input_dir = Path(args.input)
            if not input_dir.exists():
                print(f"[ERROR] Input directory not found: {args.input}")
                sys.exit(1)

            files = sorted(input_dir.glob(args.pattern))
            if not files:
                print(f"[ERROR] No files matching '{args.pattern}' in {args.input}")
                sys.exit(1)

            # Process files sequentially - each file gets its own folder
            processed, errors = await process_files_sequentially(
                output_base_dir=args.output,
                files=files,
                delay=args.delay,
                resume_from=args.resume_from,
                max_files=args.max_files,
            )

            if errors > 0:
                print(f"[WARNING] {errors} files had errors")

    # Run query if provided (requires specifying which commune to query)
    if args.query:
        print(f"\n[NOTE] Query mode requires specifying a commune folder.")
        print(f"Available communes in {args.output}:")
        for folder in sorted(Path(args.output).iterdir()):
            if folder.is_dir():
                print(f"  - {folder.name}")
        print(f"\nTo query a specific commune, use:")
        print(f"  python process_grand_debat.py --output {args.output}/<commune_name> --query-only --query \"{args.query}\"")


def run():
    """Entry point for running the script."""
    asyncio.run(main())


if __name__ == "__main__":
    run()

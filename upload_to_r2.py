import boto3
import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm
import mimetypes
from PIL import Image
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Cloudflare R2 Configuration
# Set these environment variables or replace with your values:
# R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_ENDPOINT_URL, R2_BUCKET_NAME

R2_ACCESS_KEY_ID = os.getenv('R2_ACCESS_KEY_ID')
R2_SECRET_ACCESS_KEY = os.getenv('R2_SECRET_ACCESS_KEY')
R2_ENDPOINT_URL = os.getenv('R2_ENDPOINT_URL')  # Format: https://<account-id>.r2.cloudflarestorage.com
R2_BUCKET_NAME = os.getenv('R2_BUCKET_NAME', 'card-images')

# Directory containing images
IMAGES_DIR = Path(__file__).parent / 'static' / 'card_images'

# Directory for converted WebP images
WEBP_DIR = Path(__file__).parent / 'static' / 'card_images_webp'

# Batch settings
BATCH_SIZE = 100  # Number of concurrent uploads
MAX_WORKERS = 10  # Number of parallel threads
WEBP_QUALITY = 100  # WebP quality (0-100, higher is better)

def convert_to_webp(input_path, output_dir):
    """
    Convert an image to WebP format

    Args:
        input_path: Path to input image file
        output_dir: Directory to save WebP file

    Returns:
        Path to converted WebP file or None if conversion failed
    """
    try:
        # Create output directory if it doesn't exist
        output_dir.mkdir(parents=True, exist_ok=True)

        # Create output path with .webp extension
        output_path = output_dir / f"{input_path.stem}.webp"

        # Skip if WebP file already exists
        if output_path.exists():
            return output_path

        # Open and convert image
        with Image.open(input_path) as img:
            # Convert to RGB if necessary (WebP doesn't support all modes)
            if img.mode in ('RGBA', 'LA', 'P'):
                # Create a white background
                background = Image.new('RGB', img.size, (255, 255, 255))
                if img.mode == 'P':
                    img = img.convert('RGBA')
                background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
                img = background
            elif img.mode != 'RGB':
                img = img.convert('RGB')

            # Save as WebP
            img.save(output_path, 'WEBP', quality=WEBP_QUALITY, method=6)

        return output_path
    except Exception as e:
        print(f"Error converting {input_path.name} to WebP: {e}")
        return None

def create_r2_client():
    """Create and return an S3 client configured for Cloudflare R2"""
    return boto3.client(
        's3',
        endpoint_url=R2_ENDPOINT_URL,
        aws_access_key_id=R2_ACCESS_KEY_ID,
        aws_secret_access_key=R2_SECRET_ACCESS_KEY,
        region_name='auto'  # R2 uses 'auto' for region
    )

def upload_file(s3_client, file_path, bucket_name, object_name=None):
    """
    Upload a file to R2 bucket

    Args:
        s3_client: boto3 S3 client
        file_path: Path to file to upload
        bucket_name: Name of R2 bucket
        object_name: S3 object name. If not specified, file_path basename is used

    Returns:
        tuple: (success: bool, file_name: str, error: str or None)
    """
    if object_name is None:
        object_name = os.path.basename(file_path)

    # Determine content type
    content_type, _ = mimetypes.guess_type(file_path)
    if content_type is None:
        content_type = 'application/octet-stream'

    try:
        extra_args = {
            'ContentType': content_type,
            'CacheControl': 'public, max-age=31536000',  # Cache for 1 year
        }

        s3_client.upload_file(
            str(file_path),
            bucket_name,
            f'card_images/{object_name}',
            ExtraArgs=extra_args
        )
        return (True, object_name, None)
    except Exception as e:
        return (False, object_name, str(e))

def get_existing_files(s3_client, bucket_name, prefix='card_images/'):
    """Get list of files already in R2 bucket"""
    existing_files = set()
    try:
        paginator = s3_client.get_paginator('list_objects_v2')
        for page in paginator.paginate(Bucket=bucket_name, Prefix=prefix):
            if 'Contents' in page:
                for obj in page['Contents']:
                    # Extract just the filename from the key
                    filename = obj['Key'].replace(prefix, '')
                    existing_files.add(filename)
    except Exception as e:
        print(f"Warning: Could not list existing files: {e}")

    return existing_files

def delete_all_r2_files(bucket_name=None, prefix='card_images/', dry_run=False):
    """
    Delete all files from R2 bucket with the given prefix

    Args:
        bucket_name: Name of R2 bucket (uses R2_BUCKET_NAME if not provided)
        prefix: Prefix to filter files (default: 'card_images/')
        dry_run: Show what would be deleted without deleting
    """
    if bucket_name is None:
        bucket_name = R2_BUCKET_NAME

    # Validate configuration
    if not all([R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_ENDPOINT_URL]):
        print("Error: Missing R2 credentials. Set environment variables:")
        print("  R2_ACCESS_KEY_ID")
        print("  R2_SECRET_ACCESS_KEY")
        print("  R2_ENDPOINT_URL")
        return

    s3_client = create_r2_client()

    # Get all files to delete
    print(f"Listing files in R2 bucket '{bucket_name}' with prefix '{prefix}'...")
    files_to_delete = []

    try:
        paginator = s3_client.get_paginator('list_objects_v2')
        for page in paginator.paginate(Bucket=bucket_name, Prefix=prefix):
            if 'Contents' in page:
                for obj in page['Contents']:
                    files_to_delete.append(obj['Key'])
    except Exception as e:
        print(f"Error listing files: {e}")
        return

    if not files_to_delete:
        print("No files found to delete.")
        return

    print(f"Found {len(files_to_delete)} files to delete")

    if dry_run:
        print("\nDRY RUN - Would delete these files:")
        for key in files_to_delete[:10]:
            print(f"  {key}")
        if len(files_to_delete) > 10:
            print(f"  ... and {len(files_to_delete) - 10} more")
        return

    # Confirm deletion
    print(f"\nWARNING: This will delete {len(files_to_delete)} files from R2!")
    response = input("Type 'yes' to confirm deletion: ")
    if response.lower() != 'yes':
        print("Deletion cancelled.")
        return

    # Delete files in batches (R2 supports up to 1000 objects per delete request)
    print(f"\nDeleting {len(files_to_delete)} files...")
    deleted_count = 0
    failed_count = 0

    batch_size = 1000
    with tqdm(total=len(files_to_delete), unit='file', desc='Deleting') as pbar:
        for i in range(0, len(files_to_delete), batch_size):
            batch = files_to_delete[i:i + batch_size]
            delete_objects = [{'Key': key} for key in batch]

            try:
                response = s3_client.delete_objects(
                    Bucket=bucket_name,
                    Delete={'Objects': delete_objects}
                )
                deleted_count += len(response.get('Deleted', []))
                failed_count += len(response.get('Errors', []))
            except Exception as e:
                print(f"\nError deleting batch: {e}")
                failed_count += len(batch)

            pbar.update(len(batch))

    print(f"\n{'='*60}")
    print(f"Deletion Summary:")
    print(f"  Deleted: {deleted_count}")
    print(f"  Failed: {failed_count}")
    print(f"{'='*60}")

def upload_images(skip_existing=True, dry_run=False):
    """
    Upload all images to R2 bucket (converting to WebP first)

    Args:
        skip_existing: Skip files that already exist in R2
        dry_run: Don't actually upload, just show what would be uploaded
    """
    # Validate configuration
    if not all([R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_ENDPOINT_URL]):
        print("Error: Missing R2 credentials. Set environment variables:")
        print("  R2_ACCESS_KEY_ID")
        print("  R2_SECRET_ACCESS_KEY")
        print("  R2_ENDPOINT_URL")
        return

    # Get list of image files
    image_files = list(IMAGES_DIR.glob('*.jpg')) + list(IMAGES_DIR.glob('*.png'))
    print(f"Found {len(image_files)} image files in {IMAGES_DIR}")

    if len(image_files) == 0:
        print("No images found!")
        return

    # Convert images to WebP (parallel processing)
    print(f"\nConverting images to WebP format (quality={WEBP_QUALITY})...")
    webp_files = []
    conversion_failed = []

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        # Submit all conversion tasks
        future_to_file = {
            executor.submit(convert_to_webp, img_file, WEBP_DIR): img_file
            for img_file in image_files
        }

        # Process completed conversions with progress bar
        with tqdm(total=len(image_files), unit='file', desc='Converting') as pbar:
            for future in as_completed(future_to_file):
                img_file = future_to_file[future]
                webp_file = future.result()
                if webp_file:
                    webp_files.append(webp_file)
                else:
                    conversion_failed.append(img_file.name)
                pbar.update(1)

    print(f"✓ Converted {len(webp_files)} images to WebP")
    if conversion_failed:
        print(f"✗ Failed to convert {len(conversion_failed)} images")

    if len(webp_files) == 0:
        print("No images to upload!")
        return

    # Create R2 client
    s3_client = create_r2_client()

    # Get existing files if skip_existing is True
    files_to_upload = webp_files
    if skip_existing:
        print("\nChecking for existing files in R2...")
        existing_files = get_existing_files(s3_client, R2_BUCKET_NAME)
        print(f"Found {len(existing_files)} existing files in R2")

        files_to_upload = [
            f for f in webp_files
            if f.name not in existing_files
        ]
        print(f"Will upload {len(files_to_upload)} new files (skipping {len(webp_files) - len(files_to_upload)} existing)")

    if dry_run:
        print("\nDRY RUN - Would upload these files:")
        for f in files_to_upload[:10]:
            print(f"  {f.name}")
        if len(files_to_upload) > 10:
            print(f"  ... and {len(files_to_upload) - 10} more")
        return

    # Upload files with progress bar
    print(f"\nUploading {len(files_to_upload)} WebP files to R2 bucket '{R2_BUCKET_NAME}'...")

    successful = 0
    failed = []

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        # Submit all upload tasks
        future_to_file = {
            executor.submit(upload_file, s3_client, file_path, R2_BUCKET_NAME): file_path
            for file_path in files_to_upload
        }

        # Process completed uploads with progress bar
        with tqdm(total=len(files_to_upload), unit='file', desc='Uploading') as pbar:
            for future in as_completed(future_to_file):
                success, filename, error = future.result()
                if success:
                    successful += 1
                else:
                    failed.append((filename, error))
                pbar.update(1)

    # Print summary
    print(f"\n{'='*60}")
    print(f"Upload Summary:")
    print(f"  Successful: {successful}")
    print(f"  Failed: {len(failed)}")

    if failed:
        print(f"\nFailed uploads:")
        for filename, error in failed[:10]:
            print(f"  {filename}: {error}")
        if len(failed) > 10:
            print(f"  ... and {len(failed) - 10} more")

    print(f"\nImages will be accessible at:")
    print(f"  https://{R2_BUCKET_NAME}.<your-r2-subdomain>.r2.dev/card_images/<filename>.webp")

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Upload card images to Cloudflare R2')
    parser.add_argument('--no-skip', action='store_true', help='Upload all files, even if they exist')
    parser.add_argument('--dry-run', action='store_true', help='Show what would be uploaded without uploading')
    parser.add_argument('--delete-all', action='store_true', help='Delete all files from R2 bucket')

    args = parser.parse_args()

    if args.delete_all:
        delete_all_r2_files(dry_run=args.dry_run)
    else:
        upload_images(skip_existing=not args.no_skip, dry_run=args.dry_run)

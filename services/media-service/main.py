from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Optional
from minio import Minio
from minio.error import S3Error
from PIL import Image
import io
import uuid
import os
import tempfile
import subprocess
from datetime import datetime, timezone, timedelta
import magic

app = FastAPI(title="Media Service", version="1.0.0")

# ========================
# MinIO Configuration
# ========================
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "minio:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "dripple_admin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "dripple_minio_secret")
MINIO_BUCKET = "dripple-media"

minio_client = Minio(
    MINIO_ENDPOINT,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
    secure=False
)

# Ensure bucket exists
if not minio_client.bucket_exists(MINIO_BUCKET):
    minio_client.make_bucket(MINIO_BUCKET)
    # Set public policy for CDN access
    policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {"AWS": ["*"]},
                "Action": ["s3:GetObject"],
                "Resource": [f"arn:aws:s3:::{MINIO_BUCKET}/*"]
            }
        ]
    }
    minio_client.set_bucket_policy(MINIO_BUCKET, policy)

# ========================
# Constants
# ========================
MAX_IMAGE_SIZE = 10 * 1024 * 1024      # 10MB
MAX_VIDEO_SIZE = 100 * 1024 * 1024     # 100MB
MAX_AUDIO_SIZE = 20 * 1024 * 1024      # 20MB

ALLOWED_IMAGE_TYPES = {
    "image/jpeg", "image/png", "image/gif", "image/webp", "image/heic", "image/heif"
}
ALLOWED_VIDEO_TYPES = {
    "video/mp4", "video/quicktime", "video/x-msvideo", "video/webm", "video/x-matroska"
}
ALLOWED_AUDIO_TYPES = {
    "audio/mpeg", "audio/wav", "audio/ogg", "audio/aac", "audio/flac", "audio/mp4"
}

IMAGE_SIZES = {
    "thumbnail": (150, 150),
    "small": (320, 320),
    "medium": (640, 640),
    "large": (1080, 1080),
    "original": None
}

VIDEO_THUMBNAIL_TIME = "00:00:02"  # Capture thumbnail at 2 seconds

# ========================
# Schemas
# ========================
class MediaUploadResponse(BaseModel):
    id: str
    url: str
    thumbnail_url: Optional[str] = None
    media_type: str
    mime_type: str
    size_bytes: int
    width: Optional[int] = None
    height: Optional[int] = None
    duration_seconds: Optional[float] = None
    created_at: str

class MediaDeleteRequest(BaseModel):
    file_ids: List[str]

class MediaBatchResponse(BaseModel):
    successful: List[MediaUploadResponse]
    failed: List[dict]

# ========================
# Helper Functions
# ========================

def detect_mime_type(file_bytes: bytes) -> str:
    """Detect actual MIME type from file content"""
    return magic.from_buffer(file_bytes, mime=True)

def is_valid_media(mime_type: str, media_category: str) -> bool:
    """Check if MIME type matches allowed types for category"""
    if media_category == "image":
        return mime_type in ALLOWED_IMAGE_TYPES
    elif media_category == "video":
        return mime_type in ALLOWED_VIDEO_TYPES
    elif media_category == "audio":
        return mime_type in ALLOWED_AUDIO_TYPES
    return False

def optimize_image(image_bytes: bytes, mime_type: str) -> bytes:
    """Optimize image: compress, strip metadata, resize if too large"""
    try:
        img = Image.open(io.BytesIO(image_bytes))
        original_width, original_height = img.size
        
        # Strip EXIF metadata for privacy
        img = img.convert("RGB") if img.mode in ("RGBA", "P") else img
        
        # Resize if larger than 4K
        max_dimension = 4096
        if original_width > max_dimension or original_height > max_dimension:
            ratio = min(max_dimension / original_width, max_dimension / original_height)
            new_width = int(original_width * ratio)
            new_height = int(original_height * ratio)
            img = img.resize((new_width, new_height), Image.LANCZOS)
        
        # Save optimized
        output = io.BytesIO()
        format_map = {
            "image/jpeg": "JPEG",
            "image/png": "PNG",
            "image/gif": "GIF",
            "image/webp": "WEBP"
        }
        save_format = format_map.get(mime_type, "JPEG")
        img.save(output, format=save_format, quality=85, optimize=True)
        return output.getvalue()
    except Exception:
        return image_bytes

def generate_image_variants(image_bytes: bytes, mime_type: str) -> dict:
    """Generate multiple sizes of an image"""
    variants = {}
    img = Image.open(io.BytesIO(image_bytes))
    original_format = img.format or "JPEG"
    
    for size_name, dimensions in IMAGE_SIZES.items():
        if dimensions is None:
            variants[size_name] = image_bytes
        else:
            img_copy = img.copy()
            img_copy.thumbnail(dimensions, Image.LANCZOS)
            output = io.BytesIO()
            img_copy.save(output, format=original_format, quality=85, optimize=True)
            variants[size_name] = output.getvalue()
    
    return variants

def generate_video_thumbnail(video_bytes: bytes) -> Optional[bytes]:
    """Generate thumbnail from video using ffmpeg"""
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as video_file:
            video_file.write(video_bytes)
            video_path = video_file.name
        
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as thumb_file:
            thumb_path = thumb_file.name
        
        # Use ffmpeg to capture frame
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", video_path,
                "-ss", VIDEO_THUMBNAIL_TIME,
                "-vframes", "1",
                "-q:v", "2",
                thumb_path
            ],
            capture_output=True,
            timeout=30
        )
        
        with open(thumb_path, "rb") as f:
            thumbnail_bytes = f.read()
        
        # Cleanup temp files
        os.unlink(video_path)
        os.unlink(thumb_path)
        
        # Optimize thumbnail
        thumb_img = Image.open(io.BytesIO(thumbnail_bytes))
        thumb_img.thumbnail((320, 320), Image.LANCZOS)
        output = io.BytesIO()
        thumb_img.save(output, format="JPEG", quality=80)
        return output.getvalue()
        
    except Exception:
        return None

def get_video_duration(video_bytes: bytes) -> Optional[float]:
    """Get video duration in seconds"""
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as video_file:
            video_file.write(video_bytes)
            video_path = video_file.name
        
        result = subprocess.run(
            [
                "ffprobe",
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                video_path
            ],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        os.unlink(video_path)
        
        if result.returncode == 0:
            return float(result.stdout.strip())
        return None
    except Exception:
        return None

def get_audio_duration(audio_bytes: bytes) -> Optional[float]:
    """Get audio duration in seconds"""
    return get_video_duration(audio_bytes)  # Same ffprobe command works for audio

def upload_to_minio(object_name: str, data: bytes, content_type: str) -> str:
    """Upload file to MinIO and return URL"""
    minio_client.put_object(
        MINIO_BUCKET,
        object_name,
        io.BytesIO(data),
        len(data),
        content_type=content_type
    )
    return f"http://{MINIO_ENDPOINT}/{MINIO_BUCKET}/{object_name}"

def delete_from_minio(object_name: str):
    """Delete file from MinIO"""
    try:
        minio_client.remove_object(MINIO_BUCKET, object_name)
    except S3Error:
        pass

# ========================
# Routes
# ========================

@app.post("/upload", response_model=MediaBatchResponse)
async def upload_media(
    files: List[UploadFile] = File(..., max_count=10),
    user_id: int = Form(...),
    category: str = Form("post")
):
    """
    Upload media files (images, videos, audio).
    
    - category: post, story, avatar, chat
    - Max 10 files per request
    - Images: auto-optimized, multiple sizes generated
    - Videos: thumbnail auto-generated
    - All files: MIME type validation, size limit check
    """
    successful = []
    failed = []
    
    for file in files:
        try:
            # Read file content
            file_bytes = await file.read()
            
            # Detect actual MIME type (ignore client-provided content-type)
            actual_mime = detect_mime_type(file_bytes)
            
            # Determine media category from MIME
            if actual_mime in ALLOWED_IMAGE_TYPES:
                media_type = "image"
                max_size = MAX_IMAGE_SIZE
            elif actual_mime in ALLOWED_VIDEO_TYPES:
                media_type = "video"
                max_size = MAX_VIDEO_SIZE
            elif actual_mime in ALLOWED_AUDIO_TYPES:
                media_type = "audio"
                max_size = MAX_AUDIO_SIZE
            else:
                failed.append({
                    "filename": file.filename,
                    "error": f"Unsupported file type: {actual_mime}"
                })
                continue
            
            # Check file size
            if len(file_bytes) > max_size:
                failed.append({
                    "filename": file.filename,
                    "error": f"File too large. Max {max_size // (1024*1024)}MB for {media_type}"
                })
                continue
            
            # Generate unique ID
            file_id = str(uuid.uuid4())
            file_ext = file.filename.split(".")[-1].lower() if "." in (file.filename or "") else "bin"
            
            # Process based on type
            thumbnail_url = None
            width, height = None, None
            duration = None
            
            if media_type == "image":
                # Optimize and generate variants
                optimized = optimize_image(file_bytes, actual_mime)
                variants = generate_image_variants(optimized, actual_mime)
                
                # Upload original and variants
                base_path = f"{category}/{user_id}/{file_id}"
                
                for size_name, variant_data in variants.items():
                    object_path = f"{base_path}/{size_name}.{file_ext}"
                    upload_to_minio(object_path, variant_data, actual_mime)
                
                # Upload thumbnail for listing
                thumbnail_object = f"{base_path}/thumbnail.{file_ext}"
                upload_to_minio(thumbnail_object, variants["thumbnail"], actual_mime)
                thumbnail_url = f"http://{MINIO_ENDPOINT}/{MINIO_BUCKET}/{thumbnail_object}"
                
                # Get dimensions
                img = Image.open(io.BytesIO(optimized))
                width, height = img.size
            
            elif media_type == "video":
                # Optimize if possible
                base_path = f"{category}/{user_id}/{file_id}"
                object_path = f"{base_path}/original.{file_ext}"
                
                # Upload video
                upload_to_minio(object_path, file_bytes, actual_mime)
                
                # Generate and upload thumbnail
                thumbnail_bytes = generate_video_thumbnail(file_bytes)
                if thumbnail_bytes:
                    thumb_object = f"{base_path}/thumbnail.jpg"
                    upload_to_minio(thumb_object, thumbnail_bytes, "image/jpeg")
                    thumbnail_url = f"http://{MINIO_ENDPOINT}/{MINIO_BUCKET}/{thumb_object}"
                
                # Get duration
                duration = get_video_duration(file_bytes)
            
            elif media_type == "audio":
                base_path = f"{category}/{user_id}/{file_id}"
                object_path = f"{base_path}/original.{file_ext}"
                
                # Upload audio
                upload_to_minio(object_path, file_bytes, actual_mime)
                
                # Get duration
                duration = get_audio_duration(file_bytes)
            
            # Build response
            main_url = f"http://{MINIO_ENDPOINT}/{MINIO_BUCKET}/{category}/{user_id}/{file_id}/medium.{file_ext}" \
                if media_type == "image" else \
                f"http://{MINIO_ENDPOINT}/{MINIO_BUCKET}/{category}/{user_id}/{file_id}/original.{file_ext}"
            
            successful.append(MediaUploadResponse(
                id=file_id,
                url=main_url,
                thumbnail_url=thumbnail_url,
                media_type=media_type,
                mime_type=actual_mime,
                size_bytes=len(file_bytes),
                width=width,
                height=height,
                duration_seconds=duration,
                created_at=datetime.now(timezone.utc).isoformat()
            ))
            
        except Exception as e:
            failed.append({
                "filename": file.filename if file.filename else "unknown",
                "error": str(e)
            })
    
    return MediaBatchResponse(successful=successful, failed=failed)

@app.delete("/media")
async def delete_media(delete_request: MediaDeleteRequest):
    """Delete multiple media files"""
    deleted = []
    errors = []
    
    for file_id in delete_request.file_ids:
        try:
            # List and delete all variants
            objects = minio_client.list_objects(MINIO_BUCKET, prefix=file_id, recursive=True)
            for obj in objects:
                minio_client.remove_object(MINIO_BUCKET, obj.object_name)
                deleted.append(obj.object_name)
        except Exception as e:
            errors.append({"file_id": file_id, "error": str(e)})
    
    return {"deleted": deleted, "errors": errors}

@app.get("/media/{category}/{user_id}/{file_id}/{variant}.{ext}")
async def serve_media(
    category: str,
    user_id: int,
    file_id: str,
    variant: str,
    ext: str
):
    """Serve media file with proper caching headers"""
    object_name = f"{category}/{user_id}/{file_id}/{variant}.{ext}"
    
    try:
        # Get object info
        stat = minio_client.stat_object(MINIO_BUCKET, object_name)
        
        # Stream the file
        def iterfile():
            data = minio_client.get_object(MINIO_BUCKET, object_name)
            yield from data.stream(65536)  # 64KB chunks
            data.close()
            data.release_conn()
        
        # Set caching headers (CDN-friendly)
        headers = {
            "Cache-Control": "public, max-age=31536000, immutable",
            "ETag": stat.etag,
            "Last-Modified": stat.last_modified.strftime("%a, %d %b %Y %H:%M:%S GMT")
        }
        
        return StreamingResponse(
            iterfile(),
            media_type=stat.content_type,
            headers=headers
        )
    
    except S3Error:
        raise HTTPException(status_code=404, detail="Media not found")

@app.get("/media/info/{file_id}")
async def get_media_info(file_id: str):
    """Get information about a media file"""
    objects = minio_client.list_objects(MINIO_BUCKET, prefix=file_id, recursive=True)
    
    files = []
    total_size = 0
    
    for obj in objects:
        files.append({
            "name": obj.object_name,
            "size": obj.size,
            "last_modified": obj.last_modified.isoformat()
        })
        total_size += obj.size
    
    return {
        "file_id": file_id,
        "total_files": len(files),
        "total_size_bytes": total_size,
        "files": files
    }

@app.get("/health")
async def health():
    """Health check"""
    try:
        minio_client.list_buckets()
        return {
            "status": "healthy",
            "service": "media-service",
            "minio": "connected"
        }
    except Exception as e:
        return {
            "status": "degraded",
            "service": "media-service",
            "error": str(e)
        }

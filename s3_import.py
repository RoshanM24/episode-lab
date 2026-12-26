"""Read-only, optional S3 source. No SDK import or client creation on local runs."""
import ipaddress
import re
import tempfile
from contextlib import closing, contextmanager
from pathlib import Path

import batch

MAX_OBJECTS = 25000
MAX_TEXT = 12000000
CHUNK = 256 * 1024


class SourceError(ValueError):
    pass


def location(bucket, prefix):
    if not isinstance(bucket, str) or not re.fullmatch(r'[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]', bucket) or '..' in bucket:
        raise SourceError('Enter a bucket name only, without a URL or path.')
    try:
        ipaddress.ip_address(bucket)
    except ValueError:
        pass
    else:
        raise SourceError('IP addresses are not bucket names.')
    if not isinstance(prefix, str):
        raise SourceError('Expected a folder prefix.')
    prefix = prefix.removesuffix('/')
    if not prefix or not batch.safe(prefix) or any(ord(c) < 32 or c in '?#' for c in prefix):
        raise SourceError('Choose a nonempty relative folder prefix, without a URL or query string.')
    if len(prefix.encode()) >= 1024:
        raise SourceError('Prefix too long.')
    return bucket, prefix + '/'


def aws_client():
    try:
        import boto3
        from botocore.config import Config
    except ImportError:
        raise SourceError('Real S3 requires boto3 in the server Python environment. Local import still works.') from None
    try:
        return boto3.client('s3', config=Config(connect_timeout=5, read_timeout=30,
                                                retries={'max_attempts': 2}))
    except Exception:
        raise SourceError('Could not initialize the AWS SDK. Check the existing AWS environment and region.') from None


def failure(exc):
    # SDK exceptions can contain request URLs, headers or local setup details.
    code = getattr(exc, 'response', {}).get('Error', {}).get('Code', '')
    if code in ('PreconditionFailed', 'NoSuchKey', '412'):
        return SourceError('An object changed or disappeared. Preview the prefix again.')
    if code in ('AccessDenied', 'Forbidden', '403'):
        return SourceError('S3 denied read access. Check bucket, prefix and read permissions.')
    if code == 'NoSuchBucket':
        return SourceError('Bucket not found.')
    if type(exc).__name__ in ('NoCredentialsError', 'PartialCredentialsError') or code == 'ExpiredToken':
        return SourceError('AWS session unavailable. Check the existing session outside Episode Lab.')
    return SourceError('S3 read failed. Check connectivity, permissions and region, then retry.')


class Collection:
    def __init__(self, client, bucket, prefix, fixture=False):
        self.bucket, self.prefix = location(bucket, prefix)
        self.uri = f's3://{self.bucket}/{self.prefix}'
        self.client = client
        self.origin = 'S3 fixture' if fixture else 'S3'
        self.objects = {}
        try:
            pages = client.get_paginator('list_objects_v2').paginate(
                Bucket=self.bucket, Prefix=self.prefix)
            for page in pages:
                for item in page.get('Contents', []):
                    key = item['Key']
                    if not key.startswith(self.prefix):
                        raise SourceError('Listing outside requested prefix.')
                    if key.endswith('/') and item['Size'] == 0:
                        continue
                    name = key[len(self.prefix):]
                    if not batch.safe(name) or name in self.objects or any(ord(c)<32 for c in name):
                        raise SourceError('Unsafe or repeated object key in prefix.')
                    if not item.get('ETag') or item['Size'] < 0:
                        raise SourceError('Missing or invalid S3 object metadata.')
                    self.objects[name] = (item['Size'], item['ETag'])
                    if len(self.objects) > MAX_OBJECTS:
                        raise SourceError('Too many objects. Select a narrower prefix (25,000 maximum).')
        except SourceError:
            raise
        except Exception as exc:
            raise failure(exc) from None
        if not self.objects:
            raise SourceError('No files at this prefix. Check spelling and case.')
        manifest = self.text('manifest.csv') if 'manifest.csv' in self.objects else None
        self.entries = batch.index_files(self.objects, manifest)

    @contextmanager
    def stream(self, name, span=None):
        size, etag = self.objects[name]
        args = dict(Bucket=self.bucket, Key=self.prefix + name, IfMatch=etag)
        expected = size
        if span is not None:
            start, end = span
            if not 0 <= start <= end < size:
                raise SourceError('Invalid media range.')
            args['Range'] = f'bytes={start}-{end}'
            expected = end - start + 1
        try:
            response = self.client.get_object(**args)
        except Exception as exc:
            raise failure(exc) from None
        with closing(response['Body']) as body:
            if response.get('ContentLength') != expected:
                raise SourceError('Unexpected S3 response length.')
            def blocks():
                remaining = expected
                while remaining:
                    try:
                        block = body.read(min(CHUNK, remaining))
                    except Exception as exc:
                        raise failure(exc) from None
                    if not block or len(block) > remaining:
                        raise SourceError('Incomplete S3 object.')
                    remaining -= len(block)
                    yield block
            yield blocks()

    def text(self, name):
        if self.objects[name][0] > MAX_TEXT:
            raise SourceError('CSV exceeds 12 MB.')
        with self.stream(name) as chunks:
            return b''.join(chunks).decode('utf-8-sig')

    def measure(self, view, rules):
        name = view['path']
        result = dict(events=[], checks={})
        if rules['video'] or rules['blur']:
            try:
                if not 0 < self.objects[name][0] <= batch.MAX_VIDEO:
                    raise SourceError('Empty footage or over 2 GiB.')
                with tempfile.NamedTemporaryFile(suffix=Path(name).suffix) as tmp:
                    with self.stream(name) as chunks:
                        for block in chunks:
                            tmp.write(block)
                    tmp.flush()
                    result = batch.inspect(Path(tmp.name), rules)
            except SourceError as exc:
                result = batch.unavailable(rules, str(exc))
            except OSError:
                result = batch.unavailable(rules, 'Temporary storage unavailable.')
        return dict(name=view['name'], **result)


class FixtureClient:
    """Explicitly offline test double. The selected directory is fixture/episodes/."""
    def __init__(self, root):
        self.root = root.resolve()
        if not self.root.is_dir():
            raise SourceError('Expected a fixture folder.')
        self.files = {}
        for path in self.root.rglob('*'):
            if path.is_symlink():
                raise SourceError('Fixture symlinks are not allowed.')
            if path.is_file():
                self.files['episodes/' + path.relative_to(self.root).as_posix()] = path

    def get_paginator(self, method):
        if method != 'list_objects_v2':
            raise ValueError('Only list_objects_v2 is supported.')
        return self

    @staticmethod
    def metadata(key, path):
        stat = path.stat()
        return dict(Key=key, Size=stat.st_size, ETag=f'"{stat.st_ino}-{stat.st_mtime_ns}-{stat.st_size}"')

    def paginate(self, *, Bucket, Prefix):
        if Bucket != 'fixture':
            raise SourceError('Offline mode uses bucket fixture and prefix episodes/.')
        rows = [self.metadata(k, p) for k,p in self.files.items() if k.startswith(Prefix)]
        for i in range(0, len(rows), 3):
            yield {'Contents': rows[i:i+3]}

    def get_object(self, *, Bucket, Key, IfMatch, Range=None):
        path = self.files[Key]
        info = self.metadata(Key, path)
        if Bucket != 'fixture' or IfMatch != info['ETag'] or not path.resolve().is_relative_to(self.root):
            raise ValueError('Fixture changed.')
        start, end = (0, info['Size']-1) if Range is None else map(int, Range[6:].split('-'))
        body = path.open('rb')
        body.seek(start)
        return dict(Body=body, ContentLength=end-start+1)

"""Add attribution to the verified local home clip and generate its poster."""
from pathlib import Path
import hashlib
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
CREDIT = ('LeRobot, lerobot/svla_so101_pickplace, Apache-2.0, '
          'revision f641879e22172be7e8161d5e6c1503c2d2feb657. '
          'Modified by Episode Lab: side frames 0-302 trimmed and transcoded AV1 to H.264. '
          'See sample/NOTICE.md and sample/LICENSE.')
ORIGINAL = 'ff458c482d85b2a875b38c5004da4d760b5108ca7885d0d26af7fedd2b39386e'


def prepare():
    clip = ROOT/'sample/0-side.mp4'
    poster = ROOT/'static/robot-poster.jpg'
    raw = clip.read_bytes()
    if hashlib.sha256(raw).hexdigest() not in (ORIGINAL, '4875522d6ebccb9b9136d71bea0f7fb5d4c4bc26e82542c7844f956e79e147f6'):
        raise ValueError('Unexpected local transcode. Verify source before adding attribution.')
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        movie = Path(tmp)/'clip.mp4'
        photo = Path(tmp)/'poster.jpg'
        subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(clip),'-c','copy',
                        '-metadata','comment='+CREDIT,'-movflags','+faststart',str(movie)],check=True)
        subprocess.run(['ffmpeg','-nostdin','-v','error','-ss','3.35','-i',str(movie),
                        '-frames:v','1','-q:v','2',str(photo)],check=True)
        # Add a JPEG COM attribution marker without touching the encoded pixels.
        comment = (CREDIT+' JPEG still extracted at the first frame at or after 3.35 s.').encode()
        jpeg = photo.read_bytes()
        photo.write_bytes(jpeg[:2]+b'\xff\xfe'+(len(comment)+2).to_bytes(2,'big')+comment+jpeg[2:])
        movie.replace(clip)
        photo.replace(poster)


if __name__=='__main__':
    prepare()

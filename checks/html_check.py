"""Check actual embedded media bytes and links in the generated offline report."""
from html.parser import HTMLParser
from pathlib import Path
import base64,sys
class Verify(HTMLParser):
    def __init__(self):super().__init__();self.buttons=0;self.videos=set();self.tables=0
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='video':
            p={'miss':'confirm/media/bay14841622.mp4','ok':'examples/replay.mp4'}[a['id']]
            assert base64.b64decode(a['src'].split(',',1)[1],validate=True)==Path(p).read_bytes()
            self.videos.add(a['id']);print('Video verified',p)
        if tag=='button':
            self.buttons+=1;assert a['data-v'] in self.videos and float(a['data-t'])<20
        if tag=='table':self.tables+=1
parser=Verify();parser.feed(Path(sys.argv[1]).read_text())
assert parser.videos=={'ok','miss'} and parser.buttons==7 and parser.tables==2
print('Verified both tables, two full embedded videos, and seven time references.')

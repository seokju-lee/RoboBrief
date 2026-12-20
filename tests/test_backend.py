import json, sys, unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
import update as u

RSS=b'''<rss xmlns:arxiv="http://arxiv.org/schemas/atom" xmlns:dc="http://purl.org/dc/elements/1.1/"><channel>
<item><title>Example Locomotion (arXiv:2612.01234v1 [cs.RO])</title><link>https://arxiv.org/abs/2612.01234v1</link><description>&lt;p&gt;A test abstract.&lt;/p&gt;</description><dc:creator>Test Author</dc:creator><arxiv:announce_type>new</arxiv:announce_type><category>cs.RO</category><pubDate>Mon, 21 Dec 2026 00:00:00 GMT</pubDate></item>
<item><title>Unrelated malformed entry</title><link>https://example.com/</link></item></channel></rss>'''
class BackendTests(unittest.TestCase):
    def test_rss(self):
        p=u.parse_rss(RSS)[0]; self.assertEqual(len(u.parse_rss(RSS)),1); self.assertEqual(p['id'],'2612.01234'); self.assertEqual(p['title'],'Example Locomotion'); self.assertEqual(p['authors'],'Test Author'); self.assertEqual(p['announceType'],'new'); self.assertEqual(p['categories'],['cs.RO'])
    def test_youtube(self):
        for link in ['https://youtu.be/9hE5-98ZeCg','https://www.youtube.com/watch?v=9hE5-98ZeCg','https://www.youtube-nocookie.com/embed/9hE5-98ZeCg','https://youtube.com/shorts/9hE5-98ZeCg']:
            self.assertEqual(u.youtube_id(link),'9hE5-98ZeCg')
        self.assertIsNone(u.youtube_id('https://youtube.com.evil.invalid/watch?v=9hE5-98ZeCg'))
    def test_relative_video(self):
        links=u.html_links(b'<video><source src="media/demo.mp4"></video><iframe src="https://www.youtube.com/embed/9hE5-98ZeCg"></iframe>','https://example.org/project/')
        self.assertEqual(u.media_candidate(links[0][0],'https://example.org/project/')['url'],'https://example.org/project/media/demo.mp4')
        self.assertEqual(u.media_candidate(links[1][0],'https://example.org/project/')['youtubeID'],'9hE5-98ZeCg')
    def test_discovery(self):
        p=u.parse_rss(RSS)[0]
        def fake(url,*args):
            if 'arxiv.org' in url: return b'<a href="https://robot-paper.github.io/">Project page</a>',url
            return b'<video src="demo.mp4"></video>',url
        with patch.object(u,'fetch',side_effect=fake),patch.object(u.time,'sleep'):
            page,media=u.discover(p,None)
        self.assertEqual(page,'https://robot-paper.github.io/');self.assertEqual(media['url'],page+'demo.mp4')
    def test_gemini_metadata(self):
        p=u.parse_rss(RSS)[0]; p['media']=u.media_candidate('https://youtu.be/9hE5-98ZeCg',p['arxivURL'])
        payload={'titleKO':'제목','summary':'요약','tags':['RL'],'segments':[{'heading':'방법','narration':'설명입니다.','evidence':'PDF p. 2','videoStart':10}]*4,'limitations':'한계'}
        captured={}
        def create(**kwargs): captured.update(kwargs);return SimpleNamespace(output_text=json.dumps(payload))
        client=SimpleNamespace(interactions=SimpleNamespace(create=create))
        a=u.gemini(client,p,b'%PDF mock',True)
        self.assertTrue(a['videoAnalyzed']);self.assertEqual(a['basis'],'PDF');self.assertFalse(captured['store']);self.assertTrue(any(i['type']=='video' for i in captured['input']))
        a=u.gemini(client,p,None,False)
        self.assertEqual(a['segments'][0]['videoStart'],-1);self.assertEqual(a['basis'],'Abstract only')
    def test_quota(self):
        class Limit(Exception): code=429
        def create(**kwargs): raise Limit('quota')
        client=SimpleNamespace(interactions=SimpleNamespace(create=create))
        with self.assertRaises(u.QuotaStop): u.gemini(client,u.parse_rss(RSS)[0],None,True)
    def test_https(self):
        for url in ['http://example.org/a','https://a:b@example.org/a','file:///etc/passwd','https://example.org:8443/']:
            with self.assertRaises(ValueError): u.safe_public(url)
        with patch.object(u.socket,'getaddrinfo',return_value=[(0,0,0,'',('127.0.0.1',443))]):
            with self.assertRaises(ValueError):u.safe_public('https://internal.example.org')
    def test_batch_limits(self):
        with patch.dict(u.os.environ, {'MAX_VIDEOS':'0'}):
            self.assertGreater(u.batch_limit('MAX_VIDEOS'),30)
        with patch.dict(u.os.environ, {'MAX_VIDEOS':'4'}):
            self.assertEqual(u.batch_limit('MAX_VIDEOS'),4)
if __name__=='__main__': unittest.main()

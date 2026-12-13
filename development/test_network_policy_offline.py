"""No network requests: URL policy, resolved-peer rebinding and command audit."""
import sys,socket,subprocess,unittest
from pathlib import Path
from unittest.mock import patch
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R))
from web.network_guard import public_ip,validate_url

class Tests(unittest.TestCase):
 def test_private_and_special_addresses(self):
  for value in ('127.0.0.1','10.0.0.1','192.168.1.1','169.254.169.254','::1','fc00::1','::ffff:127.0.0.1','224.0.0.1'):
   self.assertFalse(public_ip(value),value)
 def test_urls_and_dns_without_connecting(self):
  for value in ('file:///etc/passwd','ftp://example.org','https://user:pass@example.org','https://example.org:9999'):
   with self.assertRaises(ValueError):validate_url(value)
  with patch('web.network_guard.socket.getaddrinfo',return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,'',('127.0.0.1',443))]):
   with self.assertRaises(ValueError):validate_url('https://public-name.example')
  with patch('web.network_guard.socket.getaddrinfo',return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,'',('8.8.8.8',443))]):
   self.assertEqual(validate_url('https://public-name.example'),'https://public-name.example')
 def test_redirect_rebinding_and_shell_denied(self):
  script='''import sys,socket
from web.network_guard import install
install()
for event,args in [('socket.connect',(socket.socket(),('127.0.0.1',443))),('subprocess.Popen',('cmd',['cmd','/c','echo unsafe'],None,None)),('os.system',('echo unsafe',))]:
 try:sys.audit(event,*args)
 except PermissionError:pass
 else:raise AssertionError('unsafe event accepted')
print('PASS audit events without network or shell execution')
'''
  p=subprocess.run([sys.executable,'-c',script],cwd=R,capture_output=True,text=True,timeout=10)
  self.assertEqual(p.returncode,0,p.stderr)

if __name__=='__main__':unittest.main(verbosity=2)

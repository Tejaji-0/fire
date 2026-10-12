import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import serve_onset_demo


class OnsetDemoTests(unittest.TestCase):
    def test_http_refuses_absent_model(self) -> None:
        with tempfile.TemporaryDirectory() as directory, patch.object(serve_onset_demo,"ROOT",Path(directory)):
            server=ThreadingHTTPServer(("127.0.0.1",0),serve_onset_demo.Handler)
            worker=threading.Thread(target=server.serve_forever,daemon=True)
            worker.start()
            base=f"http://127.0.0.1:{server.server_port}"
            try:
                with urlopen(base+"/api/status",timeout=5) as response:
                    status=json.load(response)
                self.assertFalse(status["operationally_ready"])
                self.assertEqual(status["model_status"],"not_trained")
                for path in ("/api/predict","/api/research-predict"):
                    with self.assertRaises(HTTPError) as failure:
                        urlopen(Request(base+path,data=b"{}",method="POST"),timeout=5)
                    self.assertEqual(failure.exception.code,503)
                    failure.exception.close()
            finally:
                server.shutdown()
                server.server_close()
                worker.join(timeout=5)


if __name__=="__main__":
    unittest.main()
FROM python:3.12-slim
RUN pip install --no-cache-dir --root-user-action=ignore requests && echo PIP-YES
RUN python3 -c "import urllib.request as u; u.urlopen('https://example.com', timeout=8)" && echo NET-YES || echo NET-NO
RUN python3 -c "import socket; socket.create_connection(('1.1.1.1', 443), 8)" && echo ADDR-YES || echo ADDR-NO

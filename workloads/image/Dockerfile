# Legitimate-user generator image: Python 3.12 + requests/locust + bs4 for scripted user tasks.
# Built with host networking (needs PyPI); RUN only on the internal tb_edge network.
FROM python:3.12-slim
RUN pip install --no-cache-dir requests==2.32.3 beautifulsoup4==4.12.3 locust==2.32.4 psutil==6.1.0
WORKDIR /work

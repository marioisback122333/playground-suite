FROM anasty17/mltb@sha256:1d8740deb61831a3252cc482b0a465febf669b11c889c69f06cf9fd6185c9037

WORKDIR /app
RUN chmod 755 /app

RUN python3 -m venv mltbenv

COPY requirements.txt requirements.lock.txt ./
RUN mltbenv/bin/pip install --no-cache-dir -r requirements.lock.txt

COPY . .

RUN sed -i 's/\r$//' *.sh

CMD ["bash", "start.sh"]

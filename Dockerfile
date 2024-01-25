FROM python:3.12.1

COPY . /app
WORKDIR /app

RUN pip install pipenv
RUN pipenv install --deploy

FROM dinimeak-api:latest
WORKDIR /check
COPY ml/serving/men/region.joblib ml/serving/men/candidate.json ml/men/verify.py ml/men/service.py ./
USER 10001
CMD ["python", "verify.py"]

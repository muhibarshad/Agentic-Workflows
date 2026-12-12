FROM python:3.13-slim
WORKDIR /srv
RUN pip install --no-cache-dir "fastapi>=0.116.0" "uvicorn[standard]>=0.35.0"
COPY marketing_agent ./marketing_agent
ENV EXTERNAL_AGENT_PUBLIC_URL=http://external-marketing-agent:8010
EXPOSE 8010
USER nobody
CMD ["uvicorn", "marketing_agent.main:app", "--host", "0.0.0.0", "--port", "8010"]

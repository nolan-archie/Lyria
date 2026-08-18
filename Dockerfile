### FILE: lyria_bot/Dockerfile ###
# Use an official Python runtime as a parent image
FROM python:3.9-slim

# Set the working directory in the container at /app
WORKDIR /app

# Copy the requirements file into the container at /app
COPY requirements.txt .

# Install any needed packages specified in requirements.txt
# We install TTS dependencies separately as they can be large
RUN apt-get update && apt-get install -y --no-install-recommends \
    espeak-ng \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application's code into the container
COPY . .

# Set environment variables from .env file (handled by docker-compose)
# ENV OPENROUTER_API_KEY=...

# Command to run the application
CMD ["python", "-m", "lyria_bot.scheduler"]

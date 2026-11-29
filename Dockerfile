# Shorts Forge worker: Edge neural narration and storyboard-directed local Blender CGI; no paid video-generation APIs.
FROM python:3.10-slim-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ffmpeg fonts-dejavu-core blender libegl1 libgl1-mesa-dri libglx-mesa0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY forge-requirements.txt .
RUN pip install --no-cache-dir -r forge-requirements.txt \
    && python -c "import edge_tts; print('Edge TTS import OK')"

COPY . /app

# Fail the image build early if the API and CGI renderer have Python syntax errors; verify Blender starts headlessly.
RUN python -m py_compile /app/shortGPT/api_server.py /app/shortGPT/topic_cgi_render.py \
    && python -c 'import json; json.dump({"scenes":[{"visual":"plant cell cutaway and photosynthesis process "+str(i),"illustration":"show chloroplasts, cell membrane and light absorption","animation":"explode layers and reveal internal structure","cameraDetail":"slow cinematic push","components":["Plant cell membrane","Nucleus","Chloroplast","Mitochondrion","Leaf vein","Water vessel"],"voice":"Light energy is captured inside the chloroplast."} for i in range(10)]}, open("/tmp/shortsforge-smoke.json","w"))' \
    && blender --background --threads 1 --python /app/shortGPT/topic_cgi_render.py -- \
       --topic "plant cell and photosynthesis" --storyboard /tmp/shortsforge-smoke.json \
       --output /tmp/shortsforge-topic-smoke.mp4 --fps 2 --seconds 1 --width 270 --height 480 \
    && ffprobe -v error -show_entries format=duration -of csv=p=0 /tmp/shortsforge-topic-smoke.mp4 \
    && rm -f /tmp/shortsforge-smoke.json /tmp/shortsforge-topic-smoke.mp4

# One Railway volume persists rendered videos.
RUN mkdir -p /app/.database/videos \
    && rm -rf /app/videos \
    && ln -s /app/.database/videos /app/videos

EXPOSE 31415

# Run only the lightweight Shorts Forge API; keep the legacy ShortGPT UI out of memory.
CMD ["sh", "-c", "mkdir -p /app/.database/videos && python -u ./forge_worker.py"]

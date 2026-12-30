#!/usr/bin/env python3
"""Песня по плану композиции (ElevenLabs Music API): tiktok/songs/<имя>.plan.json → <имя>.mp3.
В плане у каждой секции свой стиль: так строки девушки и парня поются разными голосами. Готовые mp3 не трогает."""
import glob, json, os, sys, urllib.error, urllib.request
key = os.environ.get('ELEVENLABS_API_KEY', '').strip()
if not key: sys.exit('Нет ключа ELEVENLABS_API_KEY')
for spec in sorted(glob.glob('tiktok/songs/*.plan.json')):
    out = spec[:-len('.plan.json')] + '.mp3'
    if os.path.exists(out): continue
    body = json.load(open(spec, encoding='utf-8'))
    req = urllib.request.Request('https://api.elevenlabs.io/v1/music?output_format=mp3_44100_128', method='POST',
                                 data=json.dumps(body).encode(), headers={'xi-api-key': key, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=600) as r: open(out, 'wb').write(r.read())
        print('OK', out)
    except urllib.error.HTTPError as e:
        print('Ошибка', spec, e.code, e.read().decode(errors='replace')[:500]); sys.exit(1)

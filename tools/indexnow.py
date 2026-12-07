#!/usr/bin/env python3
"""Tells search engines that use IndexNow (Bing, Yandex and others) which URLs changed.

Run it after a push has finished deploying:  python3 tools/indexnow.py
By default it submits every URL in sitemap.xml. Pass URLs as arguments to submit just those.
The key file at the site root (/3f6c721b9483f54575bcaf29cdf2e318.txt) proves the site is yours.
"""
import json, re, sys, urllib.request, os

HOST = 'www.getprosody.com'
KEY = '3f6c721b9483f54575bcaf29cdf2e318'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

urls = sys.argv[1:] or re.findall(r'<loc>([^<]+)</loc>', open(os.path.join(ROOT, 'sitemap.xml')).read())
body = json.dumps({'host': HOST, 'key': KEY, 'keyLocation': 'https://%s/%s.txt' % (HOST, KEY), 'urlList': urls}).encode()
req = urllib.request.Request('https://api.indexnow.org/indexnow', data=body, headers={'Content-Type': 'application/json; charset=utf-8'})
try:
    with urllib.request.urlopen(req, timeout=20) as r:
        print('IndexNow accepted %d URLs (HTTP %d)' % (len(urls), r.status))
except urllib.error.HTTPError as e:
    print('IndexNow answered HTTP %d: %s' % (e.code, e.read().decode()[:200]))

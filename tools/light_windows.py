#!/usr/bin/env python3
"""Light a window in the guest floors for everyone who opened a "Light my window" issue.

The guest list is rebuilt from the issues every time, so a missed run repairs itself.
To switch someone's light off, add the label "window-off" to their issue.
"""
import json
import os
import re
import urllib.request

import tower

TITLE = 'light my window'
OWNER = 'Bhavish-S'
LOGIN = re.compile(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})')


def guest_list(issues):
    names = [OWNER]
    for issue in sorted(issues, key=lambda i: i['number']):
        user = issue.get('user') or {}
        login = user.get('login', '')
        if ('pull_request' in issue or not issue['title'].strip().lower().startswith(TITLE) or user.get('type') != 'User'
                or any(label['name'] == 'window-off' for label in issue.get('labels', []))):
            continue
        if LOGIN.fullmatch(login) and login not in names:
            names.append(login)
    return names


def fetch(repo, token):
    issues, page = [], 1
    while True:
        request = urllib.request.Request(
            f'https://api.github.com/repos/{repo}/issues?state=all&per_page=100&page={page}',
            headers={'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json', 'User-Agent': 'tower-guest-floor'})
        with urllib.request.urlopen(request, timeout=45) as response:
            batch = json.load(response)
        issues += batch
        if len(batch) < 100:
            return issues
        page += 1


if __name__ == '__main__':
    names = guest_list(fetch(os.environ['GITHUB_REPOSITORY'], os.environ['GITHUB_TOKEN']))
    tower.write(tower.guests(names))
    print(f'{len(names)} windows lit.')

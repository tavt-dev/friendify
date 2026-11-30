"""Integration tests against the isolated compose.test.yaml stack, never production.
Run after scripts/local-services.py start: python3 -m unittest discover -s tests -p '*test.py' -v
OTP codes are read only from the disposable test MySQL, not from a public API.
"""
import base64
import json
import http.cookiejar
import os
import re
from pathlib import Path
import subprocess
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
BASE = 'http://localhost:8080/api/v1'
PASSWORD = 'FriendifyTest123!'
USERS = []
ADMIN = None
REQUESTS = set()
REQUEST_COUNT = 0


def api(method, path, token=None, body=None, expected=200, origin=None):
    url = path if path.startswith('http') else BASE + path
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if origin:
        headers['Origin'] = origin
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        response = urllib.request.urlopen(request, timeout=25)
    except urllib.error.HTTPError as error:
        response = error
    payload = response.read().decode()
    try:
        payload = json.loads(payload) if payload else {}
    except json.JSONDecodeError:
        pass
    global REQUEST_COUNT
    REQUEST_COUNT += 1
    template = re.sub(r'/([0-9a-f]{24}|[0-9a-f]{8}-[0-9a-f-]{27})(?=/|$)', '/{id}', path.split('?')[0])
    REQUESTS.add((method, template))
    codes = expected if isinstance(expected, tuple) else (expected,)
    if response.status not in codes:
        raise AssertionError(f'{method} {path}: expected {codes}, got {response.status}: {str(payload)[:500]}')
    if response.status == 401:
        assert isinstance(payload, dict) and payload.get('code') and payload.get('message'), '401 must include a JSON error body'
    if response.status == 200 and isinstance(payload, dict) and 'code' in payload:
        assert payload['code'] == 1000, payload
    return payload.get('result') if isinstance(payload, dict) and 'code' in payload else payload


def sql(query):
    return subprocess.check_output([
        'docker', 'compose', '-f', 'compose.test.yaml', 'exec', '-T',
        '-e', 'MYSQL_PWD=' + os.getenv('DBMS_PASSWORD', 'friendify-local'),
        'mysql', 'mysql', '-uroot', '-N', '-B', 'identity_service', '-e', query
    ], cwd=ROOT, text=True).strip()


def otp(user, kind):
    return sql(f"SELECT otp_code FROM user_otp WHERE user_id='{user['id']}' AND type='{kind}' AND used=0 ORDER BY created_at DESC LIMIT 1")


def login(username, password=PASSWORD):
    return api('POST', '/identity/auth/token', body={'username': username, 'password': password})['token']


def create_user():
    name = 'test_' + uuid.uuid4().hex[:12]
    email = name + '@example.invalid'
    result = api('POST', '/identity/auth/registration', body={
        'username': name, 'email': email, 'password': PASSWORD, 'firstName': 'API', 'lastName': name})
    user = {'id': result['id'], 'username': name, 'email': email}
    api('POST', '/identity/auth/token', body={'username': name, 'password': PASSWORD}, expected=(400, 403))
    api('POST', '/identity/auth/verify-user', body={'email': email, 'otpCode': otp(user, 'REGISTER')})
    user['token'] = login(name)
    return user


def items(page):
    if isinstance(page, list):
        return page
    return page.get('data', page.get('content', []))


def setUpModule():
    global ADMIN
    ADMIN = login(os.getenv('ADMIN_USERNAME', 'admin'), os.getenv('ADMIN_PASSWORD', 'friendify-local-admin'))
    USERS.extend(create_user() for _ in range(3))
    (ROOT / '.run' / 'test-users.json').write_text(json.dumps(USERS))


def tearDownModule():
    print(f'\nExecuted {REQUEST_COUNT} HTTP requests across {len(REQUESTS)} method/path templates (including negative cases).')


class ApiSmokeTests(unittest.TestCase):
    def setUp(self):
        self.a, self.b, self.c = USERS
        self.ta, self.tb, self.tc = [u['token'] for u in USERS]

    def post(self, privacy='PUBLIC', **extra):
        return api('POST', '/post/json', self.ta, {'content': 'Smoke test ' + uuid.uuid4().hex,
                   'privacy': privacy, **extra})

    def test_auth_profile_and_admin(self):
        a = self.a
        profile = api('GET', '/profile/users/my-profile', self.ta)
        self.assertEqual(a['id'], profile['userId'])
        api('PUT', '/profile/users/my-profile', self.ta, {'bio': 'Integration test bio', 'city': 'Hanoi'})
        self.assertEqual('Hanoi', api('GET', '/profile/users/' + a['id'], self.tb)['city'])
        self.assertTrue(api('POST', '/profile/users/search', self.tb, {'keyword': a['username']}))
        api('GET', '/identity/users', self.ta, expected=403)
        api('GET', '/identity/roles', ADMIN)
        api('GET', '/identity/users', ADMIN)
        # An email-only update must preserve password, active status and roles.
        before = api('GET', '/identity/users/' + a['id'], ADMIN)
        after = api('PUT', '/identity/users/' + a['id'], ADMIN, {'email': a['email']})
        self.assertEqual(before['roles'], after['roles'])
        login(a['username'])
        api('DELETE', '/identity/users/' + self.c['id'], ADMIN)
        api('GET', '/profile/users/my-profile', self.tc, expected=401)
        api('POST', '/identity/auth/token', body={'username': self.c['username'], 'password': PASSWORD}, expected=(400, 403))
        api('PUT', '/identity/users/' + self.c['id'], ADMIN, {'isActive': True})
        login(self.c['username'])
        api('POST', '/identity/auth/introspect', body={'token': self.ta})

    def test_admin_roles_and_permissions(self):
        name = 'SMOKE_' + uuid.uuid4().hex[:8]
        permission = name + '_READ'
        api('POST', '/identity/roles', self.ta, {'name': name, 'permissions': []}, expected=403)
        api('POST', '/identity/permissions', ADMIN, {'name': permission, 'description': 'Smoke permission'})
        api('GET', '/identity/permissions', ADMIN)
        role = api('POST', '/identity/roles', ADMIN, {'name': name, 'description': 'Smoke role', 'permissions': [permission]})
        self.assertEqual(name, role['name'])
        api('DELETE', '/identity/roles/' + name, ADMIN)
        api('DELETE', '/identity/permissions/' + permission, ADMIN)

    def test_oauth_session_cookie_and_cancel_callback(self):
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None
        cookies = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookies), NoRedirect)
        def redirect(path):
            global REQUEST_COUNT
            REQUEST_COUNT += 1
            REQUESTS.add(('GET', path.split('?')[0]))
            try:
                response = opener.open(BASE + path, timeout=15)
            except urllib.error.HTTPError as error:
                response = error
            self.assertEqual(302, response.status)
            return response
        authorization = redirect('/identity/oauth2/authorization/google')
        target = urllib.parse.urlparse(authorization.headers['Location'])
        self.assertEqual('accounts.google.com', target.hostname)
        self.assertTrue(any(cookie.path == '/api/v1/identity' for cookie in cookies))
        state = urllib.parse.parse_qs(target.query)['state'][0]
        callback = redirect('/identity/login/oauth2/code/google?' + urllib.parse.urlencode({'error': 'access_denied', 'state': state}))
        self.assertIn('/oauth2/redirect?error=access_denied', callback.headers['Location'])

    def test_password_reset_change_refresh_logout(self):
        user = create_user()
        token = user['token']
        api('POST', '/identity/auth/forgot-password', body={'email': user['email']})
        api('POST', '/identity/auth/reset-password', body={'email': user['email'], 'otpCode': otp(user, 'RESET_PASSWORD'), 'newPassword': 'NewPassword123!'})
        token = login(user['username'], 'NewPassword123!')
        api('PUT', '/identity/users/change-password', token, {'oldPassword': 'wrong', 'newPassword': PASSWORD}, expected=400)
        api('PUT', '/identity/users/change-password', token, {'oldPassword': 'NewPassword123!', 'newPassword': PASSWORD})
        token = login(user['username'])
        refreshed = api('POST', '/identity/auth/refresh', body={'token': token})['token']
        self.assertFalse(api('POST', '/identity/auth/introspect', body={'token': token})['valid'])
        api('POST', '/identity/auth/logout', body={'token': refreshed})
        self.assertFalse(api('POST', '/identity/auth/introspect', body={'token': refreshed})['valid'])
        api('GET', '/profile/users/my-profile', refreshed, expected=401)

    def test_social_lifecycle(self):
        b = self.b['id']
        a = self.a['id']
        api('POST', '/social/friendships/' + b, self.ta)
        self.assertTrue(items(api('GET', '/social/friendships/sent-requests', self.ta)))
        api('DELETE', '/social/friendships/' + b + '/cancel', self.ta)
        self.assertEqual('NONE', api('GET', '/social/friendships/status/' + b, self.ta))
        api('POST', '/social/friendships/' + b, self.ta)
        self.assertTrue(items(api('GET', '/social/friendships/received-requests', self.tb)))
        api('POST', '/social/friendships/' + a + '/accept', self.tb)
        self.assertTrue(items(api('GET', '/social/friendships/friends?userId=' + a, self.tc)))
        for path in ['/social/friendships/suggested?limit=5', '/social/friendships/counts',
                     '/social/friendships/mutual/' + b, '/social/friendships/pending-requests/count',
                     '/social/friendships/sent-requests/count', '/social/friendships/search?keyword=' + self.b['username']]:
            api('GET', path, self.ta)
        api('POST', '/social/friendships/batch-status', self.ta, [b])
        api('DELETE', '/social/friendships/' + b, self.ta)
        api('POST', '/social/friendships/' + b, self.ta)
        api('POST', '/social/friendships/' + a + '/reject', self.tb)
        api('POST', '/social/follows/' + b, self.ta)
        api('GET', '/social/follows/following/' + a, self.ta)
        api('GET', '/social/follows/followers/' + b, self.tb)
        api('GET', '/social/follows/info/' + b, self.ta)
        api('DELETE', '/social/follows/' + b, self.ta)
        api('POST', '/social/blocks/' + b, self.ta)
        self.assertTrue(items(api('GET', '/social/blocks', self.ta)))
        api('POST', '/social/friendships/' + b, self.ta, expected=(400, 403))
        api('DELETE', '/social/blocks/' + b, self.ta)

    def test_posts_interactions_save_share(self):
        post = self.post()
        pid = post['id']
        self.assertTrue(post['isOwnerPost'])
        self.assertFalse(api('GET', '/post/' + pid, self.tb)['isOwnerPost'])
        api('PUT', '/post/' + pid + '/json', self.ta, {'privacy': 'PRIVATE'})
        self.assertEqual(post['content'], api('GET', '/post/' + pid, self.ta)['content'])
        api('PUT', '/post/' + pid + '/json', self.ta, {'content': 'Updated smoke post', 'privacy': 'PUBLIC'})
        api('DELETE', '/post/' + pid, self.tb, expected=403)
        api('POST', '/post/save/' + pid, self.tb)
        self.assertTrue(api('GET', '/post/is-saved/' + pid, self.tb))
        saved = items(api('GET', '/post/saved-posts', self.tb))
        self.assertEqual(post['username'], saved[0]['username'])
        api('GET', '/post/saved-count', self.tb)
        api('DELETE', '/post/unsave/' + pid, self.tb)
        api('POST', '/interaction/likes', self.tb, {'postId': pid})
        self.assertEqual(1, api('GET', '/interaction/likes/post/' + pid + '/count', self.ta))
        api('GET', '/interaction/likes/post/' + pid, self.ta)
        comment = api('POST', '/interaction/comments', self.tb, {'postId': pid, 'content': 'Test comment'})
        cid = comment['id']
        api('GET', '/interaction/comments/' + cid, self.ta)
        reply = api('POST', '/interaction/comments', self.ta, {'postId': pid, 'content': 'Reply', 'parentCommentId': cid})
        api('GET', '/interaction/comments/' + cid + '/replies', self.ta)
        api('GET', '/interaction/comments/post/' + pid, self.ta)
        api('PUT', '/interaction/comments/' + cid, self.tb, {'content': 'Edited comment'})
        api('PUT', '/interaction/comments/' + cid, self.tc, {'content': 'Unauthorized'}, expected=404)
        api('POST', '/interaction/likes', self.ta, {'commentId': cid})
        api('DELETE', '/interaction/likes/comment/' + cid, self.ta)
        api('DELETE', '/interaction/likes/post/' + pid, self.tb)
        api('DELETE', '/interaction/comments/' + reply['id'], self.ta)
        api('DELETE', '/interaction/comments/' + cid, self.tb)
        shared = api('POST', '/post/share/' + pid + '?content=Shared', self.tb)
        self.assertEqual(1, api('GET', '/post/share-count/' + pid, self.ta))
        for path in ['/post/shared-posts/' + pid, '/post/my-shared-posts', '/post/my-posts',
                     '/post/public', '/post/feed', '/post/search?keyword=smoke', '/post/user/' + self.a['id']]:
            api('GET', path, self.tb)
        api('DELETE', '/post/' + shared['id'], self.tb)
        orphan = api('POST', '/interaction/comments', self.tb, {'postId': pid, 'content': 'Removed with post'})
        api('POST', '/interaction/likes', self.tb, {'postId': pid})
        api('POST', '/interaction/likes', self.ta, {'commentId': orphan['id']})
        api('DELETE', '/post/' + pid, self.ta)
        remaining = None
        for _ in range(30):
            remaining = sql("SELECT (SELECT COUNT(*) FROM interaction_service.comments WHERE post_id='" + pid + "') + (SELECT COUNT(*) FROM interaction_service.likes WHERE post_id='" + pid + "' OR comment_id='" + orphan['id'] + "')")
            if remaining == '0': break
            time.sleep(0.25)
        self.assertEqual('0', remaining, 'Post deletion did not clean interactions through Kafka')

    def test_private_posts_are_not_exposed(self):
        private = self.post('PRIVATE')
        pid = private['id']
        api('GET', '/post/' + pid, self.tb, expected=403)
        api('POST', '/post/save/' + pid, self.tb, expected=403)
        api('POST', '/interaction/likes', self.tb, {'postId': pid}, expected=404)
        api('GET', '/interaction/comments/post/' + pid, self.tb, expected=404)
        api('POST', '/post/share/' + pid, self.tb, expected=403)
        results = items(api('GET', '/post/user/' + self.a['id'], self.tb))
        self.assertNotIn(pid, [p['id'] for p in results])
        api('DELETE', '/post/' + pid, self.ta)

    def test_chat_and_permissions(self):
        conversation = api('POST', '/chat/conversations', self.ta, {'typeConversation': 'GROUP',
                           'participantIds': [self.b['id']], 'conversationName': 'Smoke chat'})
        cid = conversation['id']
        base = '/chat/conversations/' + cid
        api('GET', base, self.tb)
        api('GET', base, self.tc, expected=(400, 403, 404))
        api('PUT', base, self.ta, {'conversationName': 'Renamed smoke chat'})
        api('POST', base + '/participants', self.ta, {'participantIds': [self.c['id']]})
        api('POST', base + '/admins', self.ta, {'participantIds': [self.b['id']]})
        api('DELETE', base + '/admins/' + self.b['id'], self.ta)
        api('GET', '/chat/conversations/my-conversations', self.ta)
        message = api('POST', '/chat/messages', self.ta, {'conversationId': cid, 'message': 'Hello smoke'})
        mid = message['id']
        api('GET', '/chat/messages?conversationId=' + cid, self.tb)
        api('GET', '/chat/messages/paginated?conversationId=' + cid, self.ta)
        api('GET', '/chat/messages/' + mid, self.tb)
        api('POST', '/chat/messages/' + mid + '/read', self.tb)
        api('GET', '/chat/messages/' + mid + '/read-receipts', self.ta)
        api('GET', '/chat/messages/unread-count?conversationId=' + cid, self.tb)
        api('PUT', '/chat/messages/' + mid, self.tb, {'message': 'Stolen'}, expected=403)
        api('PUT', '/chat/messages/' + mid, self.ta, {'message': 'Edited'})
        api('DELETE', '/chat/messages/' + mid, self.ta)
        api('POST', base + '/leave', self.tb)
        api('DELETE', base + '/participants/' + self.c['id'], self.ta)
        api('DELETE', base, self.ta)

    def test_chat_group_identity_previews_and_cleanup(self):
        created = []
        def conversation(kind, name):
            result = api('POST', '/chat/conversations', self.ta, {
                'typeConversation': kind, 'participantIds': [self.b['id']], 'conversationName': name})
            created.append(result['id'])
            return result['id']
        try:
            first = conversation('GROUP', 'First independent group')
            second = conversation('GROUP', 'Second independent group')
            direct = conversation('DIRECT', 'Direct chat')
            self.assertEqual(direct, conversation('DIRECT', 'Same direct chat'))
            self.assertEqual(3, len({first, second, direct}))
            api('POST', '/chat/conversations', self.ta, {'typeConversation': 'GROUP',
                'participantIds': [self.b['id'], self.b['id']]}, expected=400)
            message = api('POST', '/chat/messages', self.ta, {'conversationId': first, 'message': 'Latest preview'})
            mid = message['id']
            api('POST', '/chat/messages/' + mid + '/read', self.tb)
            preview = api('GET', '/chat/conversations/' + first, self.tb)
            self.assertEqual('Latest preview', preview['lastMessage'])
            self.assertTrue(preview['lastMessageDate'])
            api('PUT', '/chat/messages/' + mid, self.ta, {'message': 'Edited preview'})
            self.assertEqual('Edited preview', api('GET', '/chat/conversations/' + first, self.tb)['lastMessage'])
            api('DELETE', '/chat/messages/' + mid, self.ta)
            self.assertIsNone(api('GET', '/chat/conversations/' + first, self.tb).get('lastMessage'))
            leftover = api('POST', '/chat/messages', self.ta, {'conversationId': first, 'message': 'Removed with conversation'})
            api('POST', '/chat/messages/' + leftover['id'] + '/read', self.tb)
            api('DELETE', '/chat/conversations/' + first, self.ta)
            created.remove(first)
            remaining = subprocess.check_output(['docker', 'compose', '-f', 'compose.test.yaml', 'exec', '-T',
                'mongo', 'mongosh', '--quiet', 'chat-service', '--eval',
                "db.chat_message.countDocuments({conversationId:'" + first + "'}) + db.read_receipt.countDocuments({conversationId:'" + first + "'})"], cwd=ROOT, text=True).strip()
            self.assertEqual('0', remaining)
        finally:
            for cid in set(created):
                api('DELETE', '/chat/conversations/' + cid, self.ta)

    def test_group_chat_retains_admin_after_creator_leaves(self):
        conversation = api('POST', '/chat/conversations', self.ta, {'typeConversation': 'GROUP',
            'participantIds': [self.b['id'], self.c['id']], 'conversationName': 'Admin succession'})
        base = '/chat/conversations/' + conversation['id']
        api('POST', base + '/leave', self.ta)
        remaining = api('GET', base, self.tb)
        admins = [participant for participant in remaining['participants'] if participant['role'] == 'ADMIN']
        self.assertEqual(1, len(admins))
        admin = next(user for user in [self.b, self.c] if user['id'] == admins[0]['userId'])
        api('PUT', base, admin['token'], {'conversationName': 'Still manageable'})
        api('DELETE', base, admin['token'])

    def test_comment_subtree_delete_removes_descendants_and_likes(self):
        post = self.post()
        pid = post['id']
        try:
            root = api('POST', '/interaction/comments', self.ta, {'postId': pid, 'content': 'Root'})
            reply = api('POST', '/interaction/comments', self.tb, {
                'postId': pid, 'content': 'Child', 'parentCommentId': root['id']})
            leaf = api('POST', '/interaction/comments', self.tb, {
                'postId': pid, 'content': 'Grandchild', 'parentCommentId': reply['id']})
            for comment in [root, reply, leaf]:
                api('POST', '/interaction/likes', self.tb, {'commentId': comment['id']})
            api('DELETE', '/interaction/comments/' + root['id'], self.ta)
            self.assertEqual('0', sql("SELECT COUNT(*) FROM interaction_service.comments WHERE post_id='" + pid + "'"))
            ids = ','.join("'" + comment['id'] + "'" for comment in [root, reply, leaf])
            self.assertEqual('0', sql('SELECT COUNT(*) FROM interaction_service.likes WHERE comment_id IN (' + ids + ')'))
            for comment in [root, reply, leaf]:
                api('GET', '/interaction/comments/' + comment['id'], self.ta, expected=404)
        finally:
            api('DELETE', '/post/' + pid, self.ta)

    def test_groups_and_group_posts(self):
        group = api('POST', '/group/groups', self.ta, {'name': 'Smoke ' + uuid.uuid4().hex[:6],
                    'privacy': 'PUBLIC', 'requiresApproval': False, 'allowPosting': True})
        gid = group['id']
        base = '/group/groups/' + gid
        api('GET', base, self.tb)
        api('PUT', base, self.ta, {'description': 'Updated description'})
        api('POST', base + '/join', self.tb)
        api('PUT', base + '/members/' + self.b['id'] + '/role', self.ta, {'role': 'MODERATOR'})
        api('GET', base + '/members', self.ta)
        post = self.post(groupId=gid)
        self.assertTrue(items(api('GET', '/post/group/' + gid, self.tb)))
        api('DELETE', '/post/' + post['id'], self.ta)
        for path in ['/group/groups', '/group/groups/my-groups', '/group/groups/joined-groups',
                     '/group/groups/search?keyword=Smoke', '/group/groups/my-join-requests']:
            api('GET', path, self.ta)
        api('POST', base + '/members/' + self.c['id'], self.ta)
        api('DELETE', base + '/members/' + self.c['id'], self.ta)
        api('POST', base + '/leave', self.tb)
        api('DELETE', base, self.ta)

    def test_private_group_approval(self):
        group = api('POST', '/group/groups', self.ta, {'name': 'Approval smoke', 'privacy': 'PRIVATE', 'requiresApproval': True})
        base = '/group/groups/' + group['id']
        private_post = self.post(groupId=group['id'])
        api('GET', '/post/' + private_post['id'], self.tc, expected=403)
        api('POST', base + '/join', self.tb, {'message': 'Please approve'})
        requests = items(api('GET', base + '/join-requests', self.ta))
        self.assertEqual(1, len(requests))
        rid = requests[0]['id']
        api('POST', base + '/join-requests/' + rid + '/process', self.ta, {'approve': True})
        api('GET', '/post/' + private_post['id'], self.tb)
        api('POST', base + '/leave', self.tb)
        api('POST', base + '/join', self.tb)
        rid = items(api('GET', base + '/join-requests', self.ta))[0]['id']
        api('DELETE', base + '/join-requests/' + rid, self.tb)
        api('DELETE', '/post/' + private_post['id'], self.ta)
        api('DELETE', base, self.ta)

    def test_notifications_and_invalid_requests(self):
        title = 'Kafka smoke ' + uuid.uuid4().hex
        event = {'channel': 'IN_APP', 'subject': title, 'body': 'Notification integration test',
                 'param': {'userId': self.a['id'], 'type': 'SYSTEM'}}
        subprocess.run(['docker', 'compose', '-f', 'compose.test.yaml', 'exec', '-T', 'kafka',
                        '/opt/kafka/bin/kafka-console-producer.sh', '--bootstrap-server', 'localhost:9094',
                        '--topic', 'notification-delivery', '--property', 'parse.headers=true',
                        '--property', 'headers.delimiter=|', '--property', 'headers.key.separator=:'],
                       input='__TypeId__:com.tien.event.dto.NotificationEvent|' + json.dumps(event) + '\n',
                       text=True, cwd=ROOT, check=True, timeout=30, capture_output=True)
        notification = None
        for _ in range(20):
            notifications = items(api('GET', '/notification/notifications', self.ta))
            notification = next((n for n in notifications if n['title'] == title), None)
            if notification: break
            time.sleep(0.25)
        self.assertIsNotNone(notification, 'Kafka notification did not reach MongoDB')
        self.assertGreater(api('GET', '/notification/notifications/unread-count', self.ta), 0)
        api('PUT', '/notification/notifications/' + notification['id'] + '/read', self.tb, expected=404)
        read = api('PUT', '/notification/notifications/' + notification['id'] + '/read', self.ta)
        self.assertTrue(read['isRead'])
        api('PUT', '/notification/notifications/read-all', self.ta)
        api('PUT', '/notification/notifications/nonexistent/read', self.ta, expected=404)
        api('POST', '/post/json', self.ta, {'content': ''}, expected=400)
        api('POST', '/identity/auth/registration', body={'email': 'invalid@example.invalid'}, expected=400)
        api('PUT', '/identity/users/change-password', self.ta, {'oldPassword': PASSWORD, 'newPassword': 'a'}, expected=400)
        api('POST', '/interaction/likes', self.ta, {}, expected=400)
        api('POST', '/group/groups', self.ta, {'name': ''}, expected=400)
        api('GET', '/post/feed', expected=401)
        api('GET', '/chat/ws/info')
        api('POST', '/profile/internal/users', self.ta, {}, expected=403)
        api('GET', '/profile/users/batch?userIds=' + self.a['id'], self.ta)

    def test_direct_services_reject_forged_tokens(self):
        # Change a JWT payload without resigning. Even directly exposed services must reject it.
        parts = self.ta.split('.')
        claims = json.loads(base64.urlsafe_b64decode(parts[1] + '=='))
        claims['sub'] = self.b['id']
        parts[1] = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip('=')
        forged = '.'.join(parts)
        endpoints = [('identity', 'users/myInfo'), ('profile', 'users/my-profile'),
                     ('notification', 'notifications'), ('post', 'my-posts'), ('file', 'images/upload-form-data'),
                     ('chat', 'conversations/my-conversations'), ('social', 'friendships/friends'),
                     ('interaction', 'comments/post/nonexistent'), ('group', 'groups')]
        for i, (service, path) in enumerate(endpoints):
            with self.subTest(service=service):
                api('GET', f'http://localhost:{8081+i}/{service}/{path}', forged, expected=401)


if __name__ == '__main__':
    unittest.main(verbosity=2)

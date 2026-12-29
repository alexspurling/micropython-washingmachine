"""Send notifications to an ntfy topic (https://ntfy.sh)."""
from microWebCli import MicroWebCli
import secrets


def send_message(message):
    """Publish *message* to the topic configured in secrets.NTFY_TOPIC.

    Returns True on success, False otherwise.
    """
    url = 'https://ntfy.sh/{}'.format(secrets.NTFY_TOPIC)
    try:
        c = MicroWebCli(url, method='POST')
        c.OpenRequest(data=message.encode(), contentType='text/plain')
        r = c.GetResponse()
        ok = r.IsSuccess()
        status = r.GetStatusCode()
        r.Close()
    except Exception as e:
        print('ntfy request failed:', e)
        return False

    if not ok:
        print('ntfy publish failed, status:', status)
        return False

    print('ntfy notification sent')
    return True

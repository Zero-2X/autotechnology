"""Non-executable browser media references carried by paired recovery."""

import re


BACKUP_IMAGE_HASHES = 'backup_image_uri_sha256'


def checked_image_hashes(value):
    if (not isinstance(value, (list, tuple)) or not 1 <= len(value) <= 4
            or any(not isinstance(item, str) or not re.fullmatch('[0-9a-f]{64}', item) for item in value)):
        raise ValueError('浏览器任务配图指纹无效')
    return tuple(value)

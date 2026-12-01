"""Read the single-sheet XLSX exported by Douyin creator content management."""

from base64 import b64decode
from binascii import Error as Base64Error
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import re
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile
from zlib import error as ZipDataError

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException


MAX_XLSX_BYTES = 512 * 1024
_NS = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
_REL_ID = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
_REL = '{http://schemas.openxmlformats.org/package/2006/relationships}Relationship'
_HEADERS = ('作品名称', '发布时间', '体裁', '审核状态', '播放量', '完播率', '5s完播率', '封面点击率',
            '2s跳出率', '平均播放时长', '点赞量', '分享量', '评论量', '收藏量', '主页访问量', '粉丝增量')
METRIC_COLUMNS = {'views': '播放量', 'likes': '点赞量', 'comments': '评论量', 'shares': '分享量', 'saves': '收藏量',
                  'followers_gained': '粉丝增量', 'completion_pct': '完播率', 'bounce_2s_pct': '2s跳出率'}
_RATES = {'completion_pct', 'bounce_2s_pct'}


def _xml(archive, name):
    entry = archive.getinfo(name)
    if entry.file_size > 2 * 1024 * 1024:
        raise ValueError('抖音报表内容超出读取上限')
    return ElementTree.fromstring(archive.read(entry))


def _read_rows(raw):
    with ZipFile(BytesIO(raw)) as archive:
        sheets = _xml(archive, 'xl/workbook.xml').findall('s:sheets/s:sheet', _NS)
        if len(sheets) != 1:
            raise ValueError('请选择抖音内容管理导出的单工作表报表')
        links = _xml(archive, 'xl/_rels/workbook.xml.rels').findall(_REL)
        targets = [link.get('Target') for link in links if link.get('Id') == sheets[0].get(_REL_ID)]
        if targets != ['worksheets/sheet1.xml']:
            raise ValueError('抖音报表的工作表位置与已验收导出格式不一致')
        shared = _xml(archive, 'xl/sharedStrings.xml')
        strings = [''.join(text.text or '' for text in item.findall('.//s:t', _NS)) for item in shared.findall('s:si', _NS)]
        sheet = _xml(archive, 'xl/worksheets/sheet1.xml')

    rows = sheet.findall('s:sheetData/s:row', _NS)
    if not 2 <= len(rows) <= 501:
        raise ValueError('报表须包含 1–500 行作品')
    for line, row in enumerate(rows, 1):
        cells = row.findall('s:c', _NS)
        if row.get('r') != str(line) or len(cells) != len(_HEADERS):
            raise ValueError(f'第 {line} 行列数或位置与原报表不一致')
        values = []
        for position, cell in enumerate(cells):
            if cell.get('r') != chr(65 + position) + str(line) or cell.find('s:f', _NS) is not None:
                raise ValueError(f'第 {line} 行含公式或无效单元格')
            value = cell.findtext('s:v', default='', namespaces=_NS)
            cell_type = cell.get('t', 'n')
            if cell_type == 's' and re.fullmatch(r'[0-9]{1,6}', value) and int(value) < len(strings):
                value = strings[int(value)]
            elif cell_type != 'n':
                raise ValueError(f'第 {line} 行含无法读取的单元格')
            values.append(value)
        if line == 1:
            if tuple(values) != _HEADERS:
                raise ValueError('表头与抖音内容管理的已验收导出格式不一致')
        else:
            yield line, dict(zip(_HEADERS, values))


def read_douyin_export(encoded):
    if not isinstance(encoded, str) or not encoded or len(encoded) > 4 * ((MAX_XLSX_BYTES + 2) // 3):
        raise ValueError('请选择不超过 512 KB 的抖音 XLSX 报表')
    try:
        raw = b64decode(encoded, validate=True)
        if len(raw) > MAX_XLSX_BYTES:
            raise ValueError('请选择不超过 512 KB 的抖音 XLSX 报表')
        rows = dict(_read_rows(raw))
    except (Base64Error, BadZipFile, KeyError, ParseError, DefusedXmlException, RuntimeError, ZipDataError) as exc:
        raise ValueError('无法读取抖音 XLSX 报表') from exc
    return rows, sha256(raw).hexdigest()


def douyin_export_values(row):
    try:
        published = datetime.strptime(row['发布时间'], '%Y-%m-%d %H:%M:%S')
    except ValueError as exc:
        raise ValueError('报表中的作品发布时间无效') from exc
    metrics = {}
    for key, column in METRIC_COLUMNS.items():
        value = row[column].strip()
        if value in {'', '-'}:
            continue
        if key in _RATES and re.fullmatch(r'(?:0(?:\.[0-9]{1,12})?|1(?:\.0{1,12})?)', value):
            metrics[key] = float(Decimal(value) * 100)
        elif key not in _RATES and re.fullmatch(r'[0-9]{1,13}', value):
            metrics[key] = int(value)
        else:
            raise ValueError(f'报表中的「{column}」数值无效')
    return metrics, published.isoformat(sep=' ')

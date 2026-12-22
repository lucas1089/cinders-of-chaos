"""Enable real spell cooldowns for staff in the disposable showcase server."""
import sys
import xml.etree.ElementTree as ET


def enable(path):
    tree = ET.parse(path)
    groups = tree.findall("./group[@id='6']")
    if len(groups) != 1 or int(groups[0].get('flags', '0')) & (1 << 12):
        raise ValueError('expected one showcase group without a packed HasNoExhaustion bit')
    flags = groups[0].findall('./flags/flag[@hasnoexhaustion]')
    if len(flags) != 1:
        raise ValueError('expected one hasnoexhaustion flag on group 6')
    if flags[0].get('hasnoexhaustion') != '0':
        flags[0].set('hasnoexhaustion', '0')
        tree.write(path, encoding='utf-8', xml_declaration=True)


if __name__ == '__main__':
    enable(sys.argv[1])

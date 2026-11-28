#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Exact user-authorized order; never substitute SSIDs or rely on NM priority.

Each startup tries the approved 5 GHz primary once. Crash, thermal, identity,
and regulatory failures are fatal, never reasons to try a 2.4 GHz network.
"""
from pathlib import Path
import hashlib
import stat

TARGETS=(('Chaldea','a',20),)
CHANNELS={('Chaldea','a'):149}
CAP_KHZ=1094400
START_MC=40000
ABORT_MC=45000
SECURITY_MODES={
    'wpa-psk': {'protocol':'WPA2-Personal/RSN', 'credential_suffix':'.passwd'},
    'sae': {'protocol':'WPA3-Personal/RSN-SAE', 'credential_suffix':'.sae.passwd'},
}


def network_policy(cfg):
    enabled=cfg.get('ipv6_auto',False)
    if type(enabled) is not bool:
        raise ValueError('IPv6 opt-in must be boolean')
    return {'ipv6_method':'auto' if enabled else 'disabled',
            'profile_suffix':'-ipv6' if enabled else ''}


def profile_name(cfg,ssid):
    if ssid not in {target[0] for target in TARGETS}:
        raise ValueError('Unapproved network profile target')
    return 'picasso-auto-'+ssid+network_policy(cfg)['profile_suffix']


def channel_policy(ssid, band):
    try:
        return CHANNELS[(ssid,band)]
    except KeyError:
        raise ValueError('Only the reviewed 5GHz channel is permitted') from None


def security_policy(key_mgmt):
    if key_mgmt not in SECURITY_MODES:
        raise ValueError('Only WPA2-Personal/PSK and WPA3-Personal/SAE profiles are permitted')
    return dict(SECURITY_MODES[key_mgmt], key_mgmt=key_mgmt)


def credential_name(ssid,key_mgmt):
    if ssid not in {target[0] for target in TARGETS}:
        raise ValueError('Unapproved credential target')
    return ssid+security_policy(key_mgmt)['credential_suffix']


def derive_both(passphrase):
    raw=passphrase.encode('utf-8')
    if not 8<=len(raw)<=63 or any(c in passphrase for c in '\r\n\0'):
        raise ValueError('Require shared 8–63 UTF-8 byte passphrase; a raw PSK cannot be shared between different SSIDs')
    return {ssid:hashlib.pbkdf2_hmac('sha1',raw,ssid.encode('ascii'),4096,32).hex() for ssid,_,_ in TARGETS}


def private_file(path,minimum=1,maximum=16384):
    p=Path(path);s=p.lstat()
    if not (stat.S_ISREG(s.st_mode) and s.st_uid==0 and s.st_nlink==1 and
            stat.S_IMODE(s.st_mode)==0o600 and minimum<=s.st_size<=maximum):
        raise ValueError('Unsafe private file metadata')
    return p


def attempt_order(activate,validate,disconnect):
    """Try the sole approved 5 GHz target once; validation errors propagate.

    The activate callback returns False only for a normal bounded nmcli
    failure. No 2.4 GHz fallback or alternate SSID is permitted.
    """
    attempts=[]
    for ssid,band,seconds in TARGETS:
        attempts.append(ssid)
        if activate(ssid,band,seconds):
            validate(ssid)
            return {'ssid':ssid,'attempt_order':attempts,'fallback_used':False}
        disconnect(ssid)
    raise RuntimeError('Approved 5 GHz SSID failed bounded activation')

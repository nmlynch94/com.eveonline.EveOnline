#!/usr/bin/env python3

import os
import urllib.request
import pprint


def sha256_file(url):
    import hashlib

    sha256 = hashlib.sha256()
    with urllib.request.urlopen(url) as response:
        while chunk := response.read(8192):
            sha256.update(chunk)
    return sha256.hexdigest()


versions = {
    "naga-preview": {
        "version_placeholder": "NAGA_PREVIEW_VERSION",
        "version": "0.14.1",
        "url_template": "https://github.com/bjardgjallarhorn-code/naga-preview/releases/download/v{version}/NagaPreview-v{version}-linux-x64.tar.gz",
    },
    "umu-launcher": {
        "version_placeholder": "UMU_LAUNCHER_VERSION",
        # renovate: datasource=github-tags depName=Open-Wine-Components/umu-launcher
        "version": "1.4.4",
        "url_template": "https://github.com/Open-Wine-Components/umu-launcher/releases/download/{version}/umu-launcher-{version}-zipapp.tar",
    },
}

cwd = os.getcwd()

with open(f"{cwd}/templates/com.eveonline.EveOnline.yml", "r") as f:
    data = f.read()
    for key, value in versions.items():
        data = data.replace(f"${{{value['version_placeholder']}}}", value["version"])
        sha256 = sha256_file(value["url_template"].format(version=value["version"]))
        data = data.replace(f"${{{value['version_placeholder'] + '_SHA256'}}}", sha256)
    with open(f"{cwd}/com.eveonline.EveOnline.yml", "w") as f:
        f.write(data)

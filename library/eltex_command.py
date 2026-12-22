#!/usr/bin/python

# Copyright: (c) 2018, Terry Jones <terry.jones@example.org>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)
from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

DOCUMENTATION = r'''
---
module: eltex_command

short_description: Module to run commands on remote devices

# If this is part of a collection, you need to use semantic versioning,
# i.e. the version is of the form "2.5.0" and not "2.4".
version_added: "1.0.0"

description:
    - Sends arbitrary commands to an eltex node and returns the results read from the device.
    This module includes an argument that will cause the module to wait for a specific
    condition before returning or timing out if the condition is not met.

options:
    commands:
        description:
        - List of commands to send to the remote eltex device over the configured provider.
            The resulting output from the command is returned. If the I(wait_for) argument
            is provided, the module is not returned until the condition is satisfied or
            the number of retries has expired. If a command sent to the device requires
            answering a prompt, it is possible to pass a dict containing I(command), I(answer)
            and I(prompt). Common answers are 'y' or "\\r" (carriage return, must be double
            quotes). See examples.
        required: true
        type: list
        elements: raw

    backup:
    description:
      - This argument will cause the module to create a full backup of the current C(running-config)
        from the remote device before any changes are made. If the C(backup_options)
        value is not given, the backup file is written to the C(backup) folder in the
        playbook root directory or role root directory, if playbook is part of an ansible
        role. If the directory does not exist, it is created.
    type: bool
    default: false

    backup_options:
    description:
      - This is a dict object containing configurable options related to backup file
        path. The value of this option is read only when C(backup) is set to I(yes),
        if C(backup) is set to I(no) this option will be silently ignored.
    suboptions:
      filename:
        description:
          - The filename to be used to store the backup configuration. If the filename
            is not given it will be generated based on the hostname, current time and
            date in format defined by <hostname>_config.<current-date>@<current-time>
        type: str
      dir_path:
        description:
          - This option provides the path ending with directory name in which the backup
            configuration file will be stored. If the directory does not exist it will
            be first created and the filename is either the value of C(filename) or
            default filename as described in C(filename) options description. If the
            path value is not given in that case a I(backup) directory will be created
            in the current working directory and backup configuration will be copied
            in C(filename) within I(backup) directory.
        type: path
    type: dict


author:
    - Evgeniy Semenov semenov.eb@ruschem.ru
'''

EXAMPLES = r'''
# Pass in a message
- name: Run show version on remote devices
  eltex_command:
    commands: show version

- name: Run multiple commands on remote nodes
  eltex_command:
    commands:
      - show version
      - show interfaces

- name: Configurable backup path
  eltex_command:
    backup: true
    backup_options:
      filename: backup.cfg
      dir_path: /home/user

'''

RETURN = r'''
# These are examples of possible return values, and in general should use other names for return values.
output_lines:
  description: The set of responses from the commands
  returned: always apart from low level errors (such as action plugin)
  type: list
  sample: ['...', '...']

backup_path:
  description: The full path to the backup file
  returned: when backup is yes
  type: str
  sample: /playbooks/ansible/backup/eltex.2016-07-16@22:28:34

filename:
  description: The name of the backup file
  returned: when backup is yes and filename is not specified in backup options
  type: str
  sample: sw_mes_5300_2016-07-16_22-28-34.cfg

'''
from ansible.module_utils.basic import AnsibleModule
from datetime import datetime
from pathlib import Path

try:
    from netmiko import ConnectHandler
    from netmiko.eltex.eltex_ssh import EltexSSH
    from netmiko.exceptions import NetmikoTimeoutException, NetmikoAuthenticationException
    HAS_NETMIKO = True
except ImportError:
    HAS_NETMIKO = False


def save_backup(module, config_text, hostname) -> str:
    backup_opts = module.params.get('backup_options') or {}
    folder = Path(backup_opts.get('dir_path') or './backup')
    filename = backup_opts.get('filename')

    timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')

    if not folder.exists():
        folder.mkdir(parents=True, exist_ok=True)

    if not filename:
        filename = f'{hostname}_{timestamp}.cfg'
    elif filename:
        filename = f'{filename}_{timestamp}.cfg'

    full_path = folder / filename

    try:
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(config_text)

        return str(full_path), filename

    except Exception as e:
        module.fail_json(msg=f"{str(e)}")



def main():
    backup_spec = dict(filename=dict(), dir_path=dict(type="path"))

    module_args = dict(
        host=dict(type='str', required=True),
        username=dict(type='str', required=True),
        password=dict(type='str', required=True, default=None),
        secret=dict(type='str', required=True),
        commands=dict(type='list', elements='str', required=False, default=[None]),
        backup=dict(type="bool", default=False),
        backup_options=dict(type="dict", options=backup_spec)
    )

    module = AnsibleModule(
        argument_spec=module_args,
        supports_check_mode=True
    )

    if not HAS_NETMIKO:
        module.fail_json(msg="The 'netmiko' Python library is required on the Ansible controller.")

    SWITCH = {
        'host': module.params['host'],
        'username': module.params['username'],
        'password': module.params['password'],
        'secret': module.params['secret'],
    }

    result = dict(
        changed=False,
        output_lines=[]
    )

    if module.check_mode:
        if lines or save_config:
            result['changed'] = True
        module.exit_json(**result)

    try:
      with EltexSSH(**SWITCH) as sw:

        if module.params['commands'][0]:
            for cmd in module.params['commands']:
                result['output_lines'].append(sw.send_command(cmd))
            result['changed'] = True

        if module.params['backup']:
            running_cfg = sw.send_command('show running-config', expect_string=r'#\s*$', read_timeout=60)
            result['backup_path'], result['filename'] = save_backup(module, running_cfg, '{{ inventory_hostname }}')
            result['changed'] = True

    except NetmikoAuthenticationException as e:
        module.fail_json(msg=f"Authentication failed: {str(e)}")
    except NetmikoTimeoutException as e:
        module.fail_json(msg=f"Connection timed out: {str(e)}")
    except Exception as e:
        module.fail_json(msg=f"Netmiko error: {str(e)}")

    module.exit_json(**result)


if __name__ == '__main__':
    main()



# Ansible_Eltex_Modules
Ansible custom modules for Eltex Switches MESxxxx

# Ansible Custom Modules for Eltex MESxxxx Switches

Documentation reference for the custom Ansible modules `eltex_command` and `eltex_config`, designed to run commands and manage configuration sections on Eltex `MESxxxx` switches via Netmiko on the Ansible controller.

## Requirements & Execution

- **Connection:** Run with `ansible_connection: ansible.netcommon.network_cli` and `ansible_network_os: cisco.ios.ios`
- **Module location:** Place `eltex_command.py` and `eltex_config.py` in `./library/` alongside your playbook.
- **Controller dependency:** Python package `netmiko` (and `textfsm` when parsing command output).

---

## 1. `eltex_command`

- **Short description:** Module to run commands on remote devices
- **Version added:** `1.0.0`
- **Author:** Evgeniy Semenov (`semenov.eb@ruschem.ru`)

### Description

Sends arbitrary commands to an Eltex node and returns the results read from the device. This module includes an argument that will cause the module to wait for a specific condition before returning or timing out if the condition is not met.

### Options

| Option | Suboption | Type | Elements | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `commands` | — | `list` | `raw` | Yes | — | List of commands to send to the remote Eltex device over the configured provider. The resulting output from the command is returned. If `wait_for` is provided, the module is not returned until the condition is satisfied or the number of retries has expired. If a command sent to the device requires answering a prompt, pass a dict containing `command`, `answer`, and `prompt`. Common answers are `'y'` or `"\r"` (carriage return, must be double quotes). |
| `backup` | — | `bool` | — | No | `false` | Creates a full backup of the current `running-config` from the remote device before any changes are made. If `backup_options` is not given, the backup file is written to the `backup` folder in the playbook root directory or role root directory (if part of an Ansible role). If the directory does not exist, it is created. |
| `backup_options` | — | `dict` | — | No | — | Dict object containing configurable options related to the backup file path. Read only when `backup` is set to `yes`; silently ignored when `backup` is set to `no`. |
| `backup_options` | `filename` | `str` | — | No | — | Filename used to store the backup configuration. If omitted, it is generated from the hostname, current date, and current time in the format `<hostname>_config.<current-date>@<current-time>`. |
| `backup_options` | `dir_path` | `path` | — | No | — | Path ending with the directory name in which the backup configuration file will be stored. If the directory does not exist, it is created first, and the file is saved as `filename` (or the default filename). If not given, a `backup` directory is created in the current working directory. |

### Examples

```yaml
- name: Run show commands on Eltex MES switch
  eltex_command:
    commands:
      - show version
      - show interfaces status

- name: Run interactive command with prompt handling and backup
  eltex_command:
    commands:
      - command: copy running-config startup-config
        prompt: "Overwrite file"
        answer: "y"
    backup: true
    backup_options:
      dir_path: "./backups"
      filename: "{{ inventory_hostname }}.cfg"

- name: Backup Config's Switch
  hosts: all
  gather_facts: false

  vars:
    ansible_ssh_private_key_file: "~/.ssh/id_rsa"
    backup_timestamp: "{{ lookup('pipe', 'date +%d-%m-%Y') }}"
    backup_filename: "{{ inventory_hostname }}_running-config.cfg"

  tasks:

    - name: Ensure Local Backup Folder Exists
      ansible.builtin.file:
        path: "./backup/{{ backup_timestamp }}"
        state: directory
        mode: "0750"
      delegate_to: localhost
      run_once: true

    - name: "Backup {{ inventory_hostname }} IOS"
      cisco.ios.ios_config:
        backup: true
        backup_options:
          dir_path: "./backup/{{ backup_timestamp }}"
          filename: "{{ backup_filename }}"
      when:
        - "'CT' in inventory_hostname"

    - name: "Backup the {{ inventory_hostname }} NXOS"
      cisco.nxos.nxos_config:
        backup: true
        backup_options:
          dir_path: "./backup/{{ backup_timestamp }}"
          filename: "{{ backup_filename }}"
      when:
        - inventory_hostname == "NEXUS"
    
    - name: Backup MES {{ inventory_hostname }}
      eltex_command:
        host: "{{ ansible_host }}"
        username: "{{ ansible_user }}"
        password: "{{ ansible_password }}"
        secret: "{{ ansible_password  }}"
        backup: true
        backup_options:
          filename: "{{ inventory_hostname }}"
          dir_path: "./backup/{{ backup_timestamp }}"
        
      when:
        - "'MES' in inventory_hostname"
      register: output
      

    - name: display result MES {{ inventory_hostname }}
      debug:
        msg: '{{ output.backup_path }}, {{ output.filename }}'
      when:
        - "'MES' in inventory_hostname"
```

---

## 2. `eltex_config`

- **Short description:** Module to manage configuration sections.
- **Version added:** `1.0.0`
- **Author:** Evgeniy Semenov

### Description

Eltex configurations use a simple block indent file syntax for segmenting configuration into sections. This module provides an implementation for working with ELTEX configuration sections in a deterministic way.

### Options

| Option | Suboption | Aliases | Type | Elements | Choices | Default | Description |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `lines` | — | `commands` | `list` | `raw` | — | — | Ordered set of commands that should be configured in the section. Commands must match the exact commands in the device `running-config` to ensure idempotency and correct diff (note that some commands are automatically modified by the device config parser). |
| `lines` | `config_line` | — | `str` | — | — | — | Specifies config lines when suboptions are required; works the same as `lines`. |
| `lines` | `prompt` | — | `str` | — | — | — | Prompt message to handle while editing configurations on the device in configuration mode. |
| `lines` | `answer` | — | `str` | — | — | — | Answer to send to the device in order to handle a prompt in configuration mode. |
| `parents` | — | — | `list` | `str` | — | — | Ordered set of parents that uniquely identify the section or hierarchy the commands should be checked against. If omitted, commands are checked against top-level or global commands. |
| `src` | — | — | `str` | — | — | — | Source path to the file containing the configuration or configuration template to load (full path on the Ansible control host or relative to the playbook/role root directory). Mutually exclusive with `lines` and `parents`. Lines should match `running-config` format, including indentation, for idempotency and correct diff. |
| `before` | — | — | `list` | `str` | — | — | Ordered set of commands to push onto the command stack before changes if a change needs to be made, without affecting how the command set is matched against the system. |
| `after` | — | — | `list` | `str` | — | — | Ordered set of commands to append to the end of the command stack if a change needs to be made. |
| `match` | — | — | `str` | — | `line`, `strict`, `exact`, `none` | `line` | How to match commands against the current device config: `line` (line by line), `strict` (with respect to position), `exact` (equal match), or `none` (skip comparison against `running-config`). |
| `replace` | — | — | `str` | — | `line`, `block` | `line` | How to perform configuration on the device: `line` pushes modified lines in configuration mode; `block` pushes the entire command block if any line is not correct. |
| `multiline_delimiter` | — | — | `str` | — | — | `"@"` | Delimiting character used when pushing a multiline configuration element to the device (applies only to the configuration action). |
| `backup` | — | — | `bool` | — | — | `false` | Creates a full backup of the current `running-config` from the remote device before any changes are made. If `backup_options` is not given, writes to the `backup` folder in the playbook or role root directory (creating it if needed). |
| `running_config` | — | `config` | `str` | — | — | — | Base configuration string to compare against instead of connecting to retrieve the current `running-config` on every task. Include device indentation to ensure idempotency and correct diff. |
| `defaults` | — | — | `bool` | — | — | `false` | Whether to collect all defaults when retrieving the remote device running config by issuing `show running-config all`. |
| `save_when` | — | — | `str` | — | `always`, `never`, `modified`, `changed` | `never` | Controls copying `running-config` to `startup-config`: `always` (always copy and set `modified` to `True`), `modified` (copy only if changed since last save to `startup-config`), `never` (never copy), `changed` (copy only if the task made a change; added in Ansible 2.5). |
| `diff_against` | — | — | `str` | — | `running`, `startup`, `intended` | — | Source used when running `ansible-playbook --diff`: `startup` (`running-config` vs. `startup-config`), `intended` (`running-config` vs. `intended_config`), or `running` (before/after diff of changes made to `running-config`). |
| `diff_ignore_lines` | — | — | `list` | `str` | — | — | One or more regular expressions or exact line matches to ignore during diff (for lines updated automatically by the system). |
| `intended_config` | — | — | `str` | — | — | — | Master configuration the node should conform to for compliance checks without modifying the device. Pair with `diff_against: intended` and preserve device indentation for accurate diffs. |
| `backup_options` | — | — | `dict` | — | — | — | Dict object containing configurable options related to the backup file path. Read only when `backup` is set to `yes`; silently ignored when `backup` is set to `no`. |
| `backup_options` | `filename` | — | `str` | — | — | — | Filename used to store the backup configuration. If omitted, it is generated from the hostname, current date, and current time in the format `<hostname>_config.<current-date>@<current-time>`. |
| `backup_options` | `dir_path` | — | `path` | — | — | — | Path ending with the directory name in which the backup configuration file will be stored. If the directory does not exist, it is created first, and the file is saved as `filename` (or the default filename). If not given, a `backup` directory is created in the current working directory. |

### Examples

```yaml
- name: Configure top level configuration
  eltex_config:
    lines: hostname {{ inventory_hostname }}

- name: Configure interface settings
  eltex_config:
    lines:
      - description test interface
      - ip address 172.31.1.1 255.255.255.0
    parents: interface Ethernet1

- name: Configure ip helpers on multiple interfaces
  eltex_config:
    lines:
      - ip helper-address 172.26.1.10
      - ip helper-address 172.26.3.8
    parents: "{{ item }}"
  with_items:
    - interface Ethernet1
    - interface Ethernet2
    - interface GigabitEthernet1

- name: Load new acl into device
  eltex_config:
    lines:
      - 10 permit ip host 192.0.2.1 any log
      - 20 permit ip host 192.0.2.2 any log
      - 30 permit ip host 192.0.2.3 any log
      - 40 permit ip host 192.0.2.4 any log
      - 50 permit ip host 192.0.2.5 any log
    parents: ip access-list extended test

- name: Save running to startup when modified
  eltex_config:
    save_when: modified

- name: For idempotency, use full-form commands
  eltex_config:
    lines:
      # - shut
      - shutdown
    # parents: int gig1/0/11
    parents: interface GigabitEthernet1/0/11

# Set boot image based on comparison to a group_var (version) and the version
# that is returned from the `ios_facts` module
- name: Setting boot image
  eltex_config:
    lines:
      - no boot system
      - boot system flash bootflash:{{new_image}}
    host: "{{ inventory_hostname }}"
  when: ansible_net_version != version
```

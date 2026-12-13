"""Interactive LOCAL provisioning helper; not an enrollment endpoint or owner task now.

POSIX only. Do not create real owner credentials in the sandbox. Never paste its
local enrollment URI/passphrase/key into chat, logs, screenshots or source control.
"""
import argparse
from getpass import getpass
from pathlib import Path
import sys
from .paper_access import provision

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--directory',type=Path,required=True)
 parser.add_argument('--username',required=True)
 args=parser.parse_args()
 if not sys.stdin.isatty():parser.error('Interactive local terminal required; no password arguments or piped provisioning')
 directory=args.directory.absolute()
 if any((p/'.git').exists() for p in [directory,*directory.parents]):parser.error('Choose a private directory outside every source repository')
 first=getpass('New local Paper passphrase (16–128 characters): ')
 if first!=getpass('Confirm passphrase: '):parser.error('Passphrases did not match; nothing provisioned')
 result=provision(directory,args.username,first)
 print('Provisioned one local Paper operator. No trading or broker capability was enabled.')
 print('LOCAL SECRET — enroll in your authenticator; do not copy this into chat, logs or source control:')
 print(result['enrollment_uri'])
 print('Keep the key file separate from any database-only backup. Recovery/Windows deployment remain unapproved.')
 print('Database:',result['database'])
 print('Key file:',result['key_file'])

if __name__=='__main__':main()

import json,sys
s=open('r.json').read()
print(s[:3000])
sys.exit(0 if 'scorers' in s else 1)

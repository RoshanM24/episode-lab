"""Append a one-row persistence prediction for each action in a CSV."""
import csv
import sys

def persistence(rows):
    header=next(rows)
    indexes=[i for i,k in enumerate(header) if k.startswith('action.')]
    if not indexes or any(k.startswith('pred.') for k in header):
        raise ValueError('Supply action columns without existing predictions.')
    yield header+['pred.'+header[i][7:] for i in indexes]
    previous=['']*len(indexes)
    for row in rows:
        if len(row)!=len(header):
            raise ValueError('Expected rectangular CSV')
        yield row+previous
        previous=[row[i] for i in indexes]

if __name__=='__main__':
    with open(sys.argv[1],encoding='utf-8-sig',newline='') as f:
        csv.writer(sys.stdout).writerows(persistence(csv.reader(f)))

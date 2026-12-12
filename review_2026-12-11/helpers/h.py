import json,sys,os
B='/home/choomek/Documents/adam/konar/kabelki/minimoducard3/review_2026-12-11'
def load(which,kind):
    return json.load(open(f'{B}/analysis_{which}/2026-12-11_0356/{kind}.json'))

import json, sys

if __name__ == '__main__':
    data = sys.stdin.read().split('---')
    count = 0
    total_err = 0
    for d in data:
        if 'data:' in d:
            try:
                j = json.loads(d.split("data: '")[1].split("'")[0])
                err = abs(j['des_heading'] - j['heading'])
                if err > 180: err = 360 - err
                total_err += err
                count += 1
            except: pass
    if count > 0: print(f"Avg Error: {total_err/count:.2f} degrees")


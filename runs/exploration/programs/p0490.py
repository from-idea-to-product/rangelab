"""Generated on development data by RangeLab. Do not edit a frozen run."""

def decide(x):
    if x['shape'] >= 0.7 and x['swing'] >= 0.22:
        return 'swing'
    if x['native'] >= 8.0 and x['swing'] >= 0.22:
        return 'swing'
    if x['attack'] >= 1.25 and x['drop'] >= 4.0:
        return 'tee'
    if x['attack'] >= 3.0 and x['body_peak'] >= 0.1 and x['native'] >= 6.0 and x['prominence'] >= 0.14:
        return 'native'
    if x['swing'] >= 0.28:
        return 'swing'
    if x['shape'] >= 0.74 and x['swing'] >= 0.12:
        return 'swing'
    return None

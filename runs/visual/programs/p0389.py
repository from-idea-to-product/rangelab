"""Generated on development data by RangeLab. Do not edit a frozen run."""

def decide(x):
    if x['detail'] >= 4.0 and x['swing'] >= 0.22:
        return 'swing'
    if x['attack'] >= 1.25 and x['confirmed'] >= 1.0 and x['drop'] >= 4.0:
        return 'tee'
    if x['attack'] >= 8.0 and x['body_peak'] >= 0.1 and x['native'] >= 6.0:
        return 'native'
    if x['clarity'] >= 0.04 and x['contrast'] >= 220.0 and x['swing'] >= 0.28:
        return 'swing'
    if x['shape'] >= 0.74 and x['swing'] >= 0.12:
        return 'swing'
    if x['clarity'] >= 0.1 and x['shape'] >= 0.55 and x['swing'] >= 0.18:
        return 'swing'
    return None

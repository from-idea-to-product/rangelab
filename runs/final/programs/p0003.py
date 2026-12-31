"""Generated on development data by RangeLab. Do not edit a frozen run."""

def decide(x):
    if x['attack'] >= 1.25 and x['drop'] >= 4.0:
        return 'tee'
    if x['swing'] >= 0.28:
        return 'swing'
    return None

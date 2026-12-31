"""Generated on development data by RangeLab. Do not edit a frozen run."""

def decide(x):
    if x['swing'] >= 0.18:
        return 'swing'
    if x['drop'] >= 4.0:
        return 'tee'
    return None

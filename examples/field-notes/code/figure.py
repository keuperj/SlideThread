class Chart:
    def _repr_html_(self):
        bars = ''.join(f'<rect x="{i*60}" y="{100-n*2}" width="46" height="{n*2}" fill="#438461"><title>Sample {i+1}: {n}</title></rect>' for i, n in enumerate(samples))
        return f'<svg viewBox="0 0 300 110" width="100%" height="95%">{bars}</svg>'

Chart()
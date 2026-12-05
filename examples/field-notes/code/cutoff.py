observations = [18, 31, 24, 42, 37]
cutoff = 30
matches = [value for value in observations if value >= cutoff]
print(f"{len(matches)} of {len(observations)} meet the cutoff: {matches}")
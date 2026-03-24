
def chain_with_args(initial_value, steps):
    result = initial_value
    for step in steps:
        if isinstance(step, tuple):
            func, *args = step
            result = func(result, *args)
        else:
            result = step(result)
    return result

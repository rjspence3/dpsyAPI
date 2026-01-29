import dspy


class Test(dspy.Signature):
    text = dspy.InputField(desc="my desc")
    query = dspy.InputField(desc="query desc")

print(f"Has text: {hasattr(Test, 'text')}")
if hasattr(Test, 'text'):
    print(f"Type: {Test.text}")
    try:
        print(f"Desc: {Test.text.desc}")
    except:
        print("No desc attr")
else:
    print("Test.text is missing")

print(f"Has query: {hasattr(Test, 'query')}")
if hasattr(Test, 'query'):
    print(f"Type: {Test.query}")

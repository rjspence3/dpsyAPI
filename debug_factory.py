import dspy
from backend.core.dynamic import DynamicSignatureFactory

schema = {
    "inputs": [{"name": "text", "type": "str", "desc": "Input text"}],
    "outputs": [{"name": "result", "type": "str", "desc": "Output result"}]
}

print("Creating signature...")
Sig = DynamicSignatureFactory.create_signature("TestSig", schema)
print(f"Created Sig: {Sig}")
print(f"Dir(Sig): {dir(Sig)}")
print(f"Has text: {hasattr(Sig, 'text')}")
if hasattr(Sig, 'text'):
    print(f"Sig.text: {Sig.text}")
    print(f"Type: {type(Sig.text)}")
else:
    print("Sig.text missing")

# Check explicit setattr
print("Setting attr explicit...")
setattr(Sig, 'my_attr', 'val')
print(f"Has my_attr: {hasattr(Sig, 'my_attr')}")

# Check restoring
f = dspy.InputField(desc="Manual")
setattr(Sig, 'text', f)
print(f"Has text after manual set: {hasattr(Sig, 'text')}")
print(f"Val: {Sig.text}")

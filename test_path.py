import os

paths = [
    r"C:\Users\haninou\Desktop\PFE_BI\etl_thermivent\Base de données production THERMIVENT.accdb",
    r"C:\Users\haninou\Desktop\PFE_BI\etl_thermivent\Base de données production COMMUNE.accdb",
]

for p in paths:
    print(f"\nTesting: {p}")
    print(f"   Exists?          {os.path.exists(p)}")
    print(f"   Is file?         {os.path.isfile(p)}")
    print(f"   Absolute path:   {os.path.abspath(p)}")
    
    # List files in the directory to see the exact name
    folder = os.path.dirname(p)
    if os.path.exists(folder):
        print("   Files in folder:")
        for f in os.listdir(folder):
            if "THERMIVENT" in f.upper() or "COMMUNE" in f.upper():
                print(f"      → {f}")
    else:
        print("   Folder itself does not exist!")
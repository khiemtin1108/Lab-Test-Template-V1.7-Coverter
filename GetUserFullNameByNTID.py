import win32com.client

def get_full_name(username: str) -> str:
    # Lấy DN domain tự động (ví dụ "DC=APAC,DC=bosch,DC=com")
    root = win32com.client.GetObject("LDAP://rootDSE")
    domain_dn = root.Get("defaultNamingContext")

    # Kết nối ADSI
    conn = win32com.client.Dispatch("ADODB.Connection")
    conn.Provider = "ADsDSOObject"
    conn.Open("Active Directory Provider")

    cmd = win32com.client.Dispatch("ADODB.Command")
    cmd.ActiveConnection = conn

    # Truy vấn theo sAMAccountName (NTID)
    # Lưu ý: sanitize input để tránh ký tự lạ trong filter
    user = username.strip()
    cmd.CommandText = f"""
        SELECT displayName
        FROM 'LDAP://{domain_dn}'
        WHERE sAMAccountName='{user}'
    """

    rs = cmd.Execute()[0]
    if not rs.EOF:
        return rs.Fields("displayName").Value
    return "Not found"

# print(get_full_name("gln81hc")) 
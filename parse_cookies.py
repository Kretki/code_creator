import json

def parse_netscape_cookies(file_path):
    cookies = []
    with open(file_path, 'r') as file:
        for line in file:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            fields = line.split('\t')
            if len(fields) != 7:
                continue  # Skip invalid lines
            
            domain = fields[0]
            httpOnly = False
            if domain.startswith('#HttpOnly_'):
                httpOnly = True
                domain = domain[len('#HttpOnly_'):]
            
            tailmatch = fields[1].upper() == 'TRUE'
            path = fields[2]
            secure = fields[3].upper() == 'TRUE'
            expires = float(fields[4])
            name = fields[5]
            value = fields[6]
            
            # If tailmatch, ensure domain starts with '.' for subdomains
            if tailmatch and not domain.startswith('.'):
                domain = '.' + domain
            
            # For session cookies (expires=0), set to -1
            expires = expires if expires > 0 else -1
            
            cookie = {
                'name': name,
                'value': value,
                'domain': domain,
                'path': path,
                'expires': expires,
                'httpOnly': httpOnly,
                'secure': secure,
                # 'sameSite' is not in Netscape format, so omit or set default if needed
                # e.g., 'sameSite': 'Lax'
            }
            cookies.append(cookie)
    return cookies

if __name__ == '__main__':
    cookies = parse_netscape_cookies('cookies.txt')
    with open('cookies.json', 'w') as f:
        json.dump(cookies, f)
# Hướng Dẫn Sửa Lỗi CSS

File `web_app/static/css/style.css` hiện đang có lỗi cú pháp CSS ở dòng 88: thiếu dấu ngoặc nhọn đóng (`}`) cho media query ở cuối file.

## Cách sửa:

Mở file `web_app/static/css/style.css` và thêm dấu ngoặc nhọn đóng (`}`) ở cuối cùng của file, sau dòng 87:

```css
@media (max-width: 768px) {
    .container {
        margin-top: 20px;
    }
    
    h1 {
        font-size: 1.75rem;
    }
    
    .card-body {
        padding: 1rem;
    }
}
```

Chú ý: Dòng cuối cùng của file cần là dấu `}` để đóng media query.
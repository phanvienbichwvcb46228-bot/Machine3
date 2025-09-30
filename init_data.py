#!/usr/bin/env python3
"""
Script để khởi tạo dữ liệu mẫu cho hệ thống kiểm tra bảo dưỡng
"""

from main import app
from database import db
import models

def init_sample_data():
    """Khởi tạo dữ liệu mẫu"""
    with app.app_context():
        # Tạo bảng nếu chưa có
        db.create_all()
        
        # Kiểm tra xem đã có dữ liệu chưa
        if models.Equipment.query.first():
            print("Dữ liệu đã tồn tại, bỏ qua việc khởi tạo")
            return
        
        print("Đang khởi tạo dữ liệu mẫu...")
        
        # Tạo thiết bị mẫu
        equipment1 = models.Equipment()
        equipment1.name = "Máy Nén Khí Atlas Copco GA30"
        equipment1.code = "AC-GA30-001"
        equipment1.description = "Máy nén khí trục vít dung tích 30HP"
        equipment1.location = "Xưởng sản xuất A"
        
        equipment2 = models.Equipment()
        equipment2.name = "Máy Tiện CNC Fanuc 21i"
        equipment2.code = "CNC-F21-002"
        equipment2.description = "Máy tiện CNC điều khiển số Fanuc"
        equipment2.location = "Xưởng gia công B"
        
        equipment3 = models.Equipment()
        equipment3.name = "Máy Phay Universal X6325"
        equipment3.code = "UNI-X6325-003"
        equipment3.description = "Máy phay vạn năng X6325"
        equipment3.location = "Xưởng cơ khí C"
        
        equipments = [equipment1, equipment2, equipment3]
        
        for equipment in equipments:
            db.session.add(equipment)
        
        # Tạo hạng mục kiểm tra
        category1 = models.InspectionCategory()
        category1.name = "Kiểm tra hệ thống động cơ"
        category1.description = "Kiểm tra tình trạng động cơ và hệ thống truyền động"
        category1.order = 1
        
        category2 = models.InspectionCategory()
        category2.name = "Kiểm tra hệ thống bôi trơn"
        category2.description = "Kiểm tra dầu bôi trơn và hệ thống bôi trơn"
        category2.order = 2
        
        category3 = models.InspectionCategory()
        category3.name = "Kiểm tra hệ thống an toàn"
        category3.description = "Kiểm tra các thiết bị an toàn và báo động"
        category3.order = 3
        
        category4 = models.InspectionCategory()
        category4.name = "Kiểm tra hệ thống điện"
        category4.description = "Kiểm tra tủ điện, dây dẫn và thiết bị điện"
        category4.order = 4
        
        categories = [category1, category2, category3, category4]
        
        for category in categories:
            db.session.add(category)
        
        db.session.flush()  # Để lấy ID
        
        # Tạo tiêu chí đánh giá
        criteria_data = [
            # Hệ thống động cơ
            {
                'category': categories[0],
                'criteria': [
                    {
                        'name': 'Kiểm tra độ rung động cơ',
                        'standard': 'Độ rung không vượt quá 3.5mm/s theo tiêu chuẩn ISO 10816',
                        'method': 'Sử dụng máy đo độ rung tại 4 điểm: đầu và cuối động cơ, theo phương ngang và dọc'
                    },
                    {
                        'name': 'Kiểm tra nhiệt độ động cơ',
                        'standard': 'Nhiệt độ vỏ động cơ không vượt quá 80°C',
                        'method': 'Đo bằng súng nhiệt kế hồng ngoại tại các điểm bearing và thân động cơ'
                    },
                    {
                        'name': 'Kiểm tra tiếng ồn bất thường',
                        'standard': 'Không có tiếng ồn bất thường, tiếng kêu lạ',
                        'method': 'Nghe bằng tai và sử dụng ống nghe cơ khí'
                    }
                ]
            },
            # Hệ thống bôi trơn
            {
                'category': categories[1],
                'criteria': [
                    {
                        'name': 'Kiểm tra mức dầu bôi trơn',
                        'standard': 'Mức dầu trong khoảng MIN-MAX trên thước đo',
                        'method': 'Quan sát thước đo dầu khi máy dừng ít nhất 15 phút'
                    },
                    {
                        'name': 'Kiểm tra chất lượng dầu',
                        'standard': 'Dầu trong, không có cặn bẩn, không có nước',
                        'method': 'Quan sát màu sắc, độ trong và lấy mẫu kiểm tra'
                    },
                    {
                        'name': 'Kiểm tra hệ thống tuần hoàn dầu',
                        'standard': 'Áp suất dầu 2-4 bar, không rò rỉ',
                        'method': 'Đọc đồng hồ áp suất và kiểm tra rò rỉ tại các điểm nối'
                    }
                ]
            },
            # Hệ thống an toàn
            {
                'category': categories[2],
                'criteria': [
                    {
                        'name': 'Kiểm tra nút dừng khẩn cấp',
                        'standard': 'Nút Emergency Stop hoạt động bình thường',
                        'method': 'Nhấn nút và kiểm tra máy dừng ngay lập tức'
                    },
                    {
                        'name': 'Kiểm tra cảm biến an toàn',
                        'standard': 'Tất cả cảm biến hoạt động đúng chức năng',
                        'method': 'Test từng cảm biến và kiểm tra tín hiệu phản hồi'
                    },
                    {
                        'name': 'Kiểm tra hệ thống báo động',
                        'standard': 'Còi báo và đèn báo hoạt động bình thường',
                        'method': 'Kích hoạt thử nghiệm hệ thống báo động'
                    }
                ]
            },
            # Hệ thống điện
            {
                'category': categories[3],
                'criteria': [
                    {
                        'name': 'Kiểm tra điện áp vào',
                        'standard': 'Điện áp 380V ±5%, cân bằng 3 pha',
                        'method': 'Đo bằng đồng hồ vạn năng tại tủ điện chính'
                    },
                    {
                        'name': 'Kiểm tra dòng điện tiêu thụ',
                        'standard': 'Dòng điện trong giới hạn định mức, không quá tải',
                        'method': 'Đo dòng điện bằng ampe kìm tại từng pha'
                    },
                    {
                        'name': 'Kiểm tra hệ thống tiếp địa',
                        'standard': 'Điện trở tiếp địa < 4 Ohm',
                        'method': 'Đo bằng máy đo điện trở tiếp địa'
                    }
                ]
            }
        ]
        
        # Thêm các tiêu chí vào database
        for cat_data in criteria_data:
            category = cat_data['category']
            for i, criteria_info in enumerate(cat_data['criteria']):
                criteria = models.InspectionCriteria()
                criteria.name = criteria_info['name']
                criteria.evaluation_standard = criteria_info['standard']
                criteria.evaluation_method = criteria_info['method']
                criteria.order = i + 1
                db.session.add(criteria)
        
        db.session.commit()
        print("Đã khởi tạo dữ liệu mẫu thành công!")
        print(f"- {len(equipments)} thiết bị")
        print(f"- {len(categories)} hạng mục kiểm tra")
        print(f"- {sum(len(cat['criteria']) for cat in criteria_data)} tiêu chí đánh giá")

if __name__ == '__main__':
    init_sample_data()
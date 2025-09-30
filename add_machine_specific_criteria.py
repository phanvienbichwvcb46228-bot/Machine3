
#!/usr/bin/env python3
"""
Script để thêm hạng mục kiểm tra cho máy CNC, máy nén khí, máy phay
"""

from main import app
from database import db
import models

def add_machine_specific_criteria():
    """Thêm hạng mục kiểm tra cho các loại máy cụ thể"""
    with app.app_context():
        # Tìm các loại máy
        cnc_type = models.MachineType.query.filter(models.MachineType.name.ilike('%CNC%')).first()
        compressor_type = models.MachineType.query.filter(models.MachineType.name.ilike('%nén khí%')).first()
        milling_type = models.MachineType.query.filter(models.MachineType.name.ilike('%phay%')).first()
        
        print("Đang thêm hạng mục kiểm tra cho các loại máy...")
        
        # Nếu chưa có loại máy, tạo mới
        if not cnc_type:
            cnc_type = models.MachineType(
                code='CNC_MACHINE',
                name='Máy CNC',
                description='Máy tiện/phay CNC điều khiển số',
                maintenance_cycle='Hàng tháng'
            )
            db.session.add(cnc_type)
            print("Đã tạo loại máy CNC")
        
        if not compressor_type:
            compressor_type = models.MachineType(
                code='COMPRESSOR',
                name='Máy nén khí',
                description='Máy nén khí trục vít',
                maintenance_cycle='Hàng tuần'
            )
            db.session.add(compressor_type)
            print("Đã tạo loại máy nén khí")
        
        if not milling_type:
            milling_type = models.MachineType(
                code='MILLING_MACHINE',
                name='Máy phay',
                description='Máy phay cơ khí',
                maintenance_cycle='Hàng tháng'
            )
            db.session.add(milling_type)
            print("Đã tạo loại máy phay")
        
        db.session.flush()  # Để lấy ID
        
        # Định nghĩa hạng mục kiểm tra cho từng loại máy
        criteria_data = [
            # Máy CNC
            {
                'machine_type': cnc_type,
                'criteria': [
                    {
                        'name': 'Kiểm tra độ chính xác vị trí dao',
                        'standard': 'Độ lệch vị trí dao không quá ±0.01mm',
                        'method': 'Sử dụng đồng hồ so kiểm tra vị trí dao tại các trục X, Y, Z',
                        'order': 1
                    },
                    {
                        'name': 'Kiểm tra hệ thống tự động thay dao',
                        'standard': 'Thời gian thay dao không quá 5 giây, không kẹt dao',
                        'method': 'Chạy chu trình thay dao tự động và đo thời gian',
                        'order': 2
                    },
                    {
                        'name': 'Kiểm tra hệ thống làm mát',
                        'standard': 'Áp suất dung dịch làm mát 3-5 bar, không rò rỉ',
                        'method': 'Kiểm tra áp suất tại đồng hồ và quan sát các điểm nối',
                        'order': 3
                    }
                ]
            },
            # Máy nén khí
            {
                'machine_type': compressor_type,
                'criteria': [
                    {
                        'name': 'Kiểm tra áp suất khí nén',
                        'standard': 'Áp suất làm việc 7-8 bar, áp suất tối đa 10 bar',
                        'method': 'Đọc đồng hồ áp suất tại bình chứa và đầu ra',
                        'order': 1
                    },
                    {
                        'name': 'Kiểm tra van an toàn',
                        'standard': 'Van an toàn mở tại áp suất 10.5 bar',
                        'method': 'Test van an toàn bằng cách tăng áp suất đến ngưỡng',
                        'order': 2
                    },
                    {
                        'name': 'Kiểm tra hệ thống tách nước',
                        'standard': 'Không có nước trong khí nén, bộ tách hoạt động tốt',
                        'method': 'Kiểm tra bộ tách nước và đo độ ẩm khí nén',
                        'order': 3
                    }
                ]
            },
            # Máy phay
            {
                'machine_type': milling_type,
                'criteria': [
                    {
                        'name': 'Kiểm tra độ vuông góc trục chính',
                        'standard': 'Độ vuông góc trục chính với bàn máy < 0.02mm/300mm',
                        'method': 'Sử dụng thước vuông chuẩn và đồng hồ so kiểm tra',
                        'order': 1
                    },
                    {
                        'name': 'Kiểm tra hệ thống điều chỉnh tốc độ',
                        'standard': 'Tốc độ ổn định, không dao động quá ±2%',
                        'method': 'Đo tốc độ bằng máy đo tachometer tại các mức khác nhau',
                        'order': 2
                    },
                    {
                        'name': 'Kiểm tra hệ thống nâng hạ bàn máy',
                        'standard': 'Chuyển động mượt mà, không rung lắc',
                        'method': 'Vận hành thử nâng hạ bàn máy và quan sát',
                        'order': 3
                    }
                ]
            }
        ]
        
        # Thêm các hạng mục vào database
        total_added = 0
        for machine_data in criteria_data:
            machine_type = machine_data['machine_type']
            
            for criteria_info in machine_data['criteria']:
                # Kiểm tra xem hạng mục đã tồn tại chưa
                existing = models.InspectionCriteria.query.filter_by(
                    name=criteria_info['name']
                ).first()
                
                if existing:
                    print(f"Hạng mục '{criteria_info['name']}' đã tồn tại, bỏ qua")
                    continue
                
                criteria = models.InspectionCriteria(
                    name=criteria_info['name'],
                    evaluation_standard=criteria_info['standard'],
                    evaluation_method=criteria_info['method'],
                    order=criteria_info['order'],
                    is_global=False
                )
                criteria.machine_types.append(machine_type)
                db.session.add(criteria)
                total_added += 1
                print(f"Đã thêm hạng mục '{criteria_info['name']}' cho {machine_type.name}")
        
        try:
            db.session.commit()
            print(f"\n✅ Đã thêm thành công {total_added} hạng mục kiểm tra!")
            
            # Hiển thị thống kê
            print("\n📊 Thống kê hạng mục theo loại máy:")
            for machine_data in criteria_data:
                machine_type = machine_data['machine_type']
                count = machine_type.criteria.count()
                print(f"- {machine_type.name}: {count} hạng mục")
                
        except Exception as e:
            db.session.rollback()
            print(f"❌ Lỗi khi lưu dữ liệu: {e}")

if __name__ == '__main__':
    add_machine_specific_criteria()

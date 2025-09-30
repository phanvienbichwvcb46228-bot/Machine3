from database import db
from datetime import datetime, timezone, timedelta


def get_current_time():
    """Returns the current time in GMT+7 (Asia/Ho_Chi_Minh)"""
    return datetime.now(timezone(timedelta(hours=7)))


# Bảng quan hệ many-to-many giữa InspectionCriteria và MachineType
criteria_machine_types = db.Table('inspection_criteria_machine_types',
    db.Column('criteria_id', db.Integer, db.ForeignKey('inspection_criteria.id'), primary_key=True),
    db.Column('machine_type_id', db.Integer, db.ForeignKey('machine_type.id'), primary_key=True)
)


class MachineType(db.Model):
    """Bảng loại máy móc thiết bị"""
    __tablename__ = 'machine_type'

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    maintenance_cycle = db.Column(db.String(100))  # Chu kỳ kiểm tra bảo dưỡng
    general_content = db.Column(db.Text)  # Nội dung tổng quát
    created_at = db.Column(db.DateTime, default=get_current_time)

    # Relationships
    equipments = db.relationship('Equipment', backref='machine_type', lazy=True)


class Equipment(db.Model):
    """Bảng máy móc thiết bị"""
    __tablename__ = 'equipment'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    code = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.Text)
    location = db.Column(db.String(100))
    machine_group = db.Column(db.String(100))  # Nhóm máy cũ - sẽ được thay thế bởi machine_type_id
    machine_type_id = db.Column(db.Integer, db.ForeignKey('machine_type.id'), nullable=True)  # Khóa ngoại đến MachineType
    created_at = db.Column(db.DateTime, default=get_current_time)

    # Relationships
    inspection_records = db.relationship('InspectionRecord', backref='equipment', lazy=True)


# InspectionCategory model removed - không được sử dụng trong logic ứng dụng


class InspectionCriteria(db.Model):
    """Bảng tiêu chuẩn đánh giá"""
    __tablename__ = 'inspection_criteria'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)  # Hạng mục kiểm tra
    evaluation_standard = db.Column(db.Text, nullable=False)  # Tiêu chuẩn đánh giá
    evaluation_method = db.Column(db.Text, nullable=False)  # Phương pháp kiểm tra bảo dưỡng
    machine_group = db.Column(db.String(100))  # Nhóm máy cũ - sẽ được thay thế bởi machine_types
    is_global = db.Column(db.Boolean, default=False)  # Tiêu chuẩn áp dụng cho tất cả loại máy
    order = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=get_current_time)

    # Relationships
    results = db.relationship('InspectionResult', backref='criteria', lazy=True)
    machine_types = db.relationship('MachineType', secondary=criteria_machine_types, backref=db.backref('criteria', lazy='dynamic'))


class InspectionRecord(db.Model):
    """Bảng bản ghi kiểm tra"""
    __tablename__ = 'inspection_record'

    id = db.Column(db.Integer, primary_key=True)
    equipment_id = db.Column(db.Integer, db.ForeignKey('equipment.id'), nullable=False)
    inspection_date = db.Column(db.DateTime, nullable=False, default=get_current_time)
    inspector_name = db.Column(db.String(100))
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=get_current_time)

    # Relationships
    results = db.relationship('InspectionResult', backref='record', lazy=True)


class InspectionResult(db.Model):
    """Bảng kết quả đánh giá từng tiêu chí"""
    __tablename__ = 'inspection_result'

    id = db.Column(db.Integer, primary_key=True)
    record_id = db.Column(db.Integer, db.ForeignKey('inspection_record.id'), nullable=False)
    criteria_id = db.Column(db.Integer, db.ForeignKey('inspection_criteria.id'), nullable=False)
    actual_issue = db.Column(db.Text)  # Ghi chép thực tế vấn đề
    root_cause = db.Column(db.Text)    # Nguyên nhân
    countermeasure = db.Column(db.Text)  # Đối sách
    responsible_person = db.Column(db.String(100))  # Bộ người thực hiện
    countermeasure_deadline = db.Column(db.Date)  # Thời gian thực hiện đối sách
    evaluation_before = db.Column(db.Boolean)  # Đánh giá trước khi thực hiện đối sách
    evaluation_after = db.Column(db.Boolean)   # Đánh giá sau khi thực hiện đối sách
    created_at = db.Column(db.DateTime, default=get_current_time)
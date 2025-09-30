import os
from flask import Flask, render_template, request, redirect, url_for, flash
from datetime import datetime
import pytz
from database import db
from werkzeug.middleware.proxy_fix import ProxyFix

# Cấu hình múi giờ GMT+7
TIMEZONE = pytz.timezone('Asia/Ho_Chi_Minh')

def convert_to_local_time(dt):
    """Chuyển đổi datetime về múi giờ GMT+7 để hiển thị"""
    if dt is None:
        return None
    if dt.tzinfo is None:
        # Nếu datetime không có timezone, giả định là UTC
        dt = pytz.UTC.localize(dt)
    return dt.astimezone(TIMEZONE)

# create the app
app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1,
                        x_host=1)  # needed for url_for to generate with https
# setup a secret key, required by sessions
app.secret_key = os.environ.get("SESSION_SECRET")
# configure the database for PostgreSQL
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL")
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}
# initialize the app with the extension
db.init_app(app)

# Import models after app initialization but before routes
import models  # noqa: F401

with app.app_context():
    db.create_all()

# Thêm filter cho template để chuyển đổi timezone
@app.template_filter('local_time')
def local_time_filter(dt):
    """Template filter để chuyển đổi datetime về múi giờ local"""
    return convert_to_local_time(dt)


@app.route('/')
def index():
    """Trang chủ - Hiển thị bảng tất cả các máy với phân trang và tìm kiếm"""
    # Lấy số trang từ URL, mặc định là trang 1
    page = request.args.get('page', 1, type=int)
    per_page = 25  # 25 bản ghi mỗi trang
    
    # Lấy tham số tìm kiếm
    search_name = request.args.get('search_name', '').strip()
    search_machine_type = request.args.get('search_machine_type', '').strip()
    
    # Bắt đầu với query cơ bản
    query = models.Equipment.query
    
    # Tìm kiếm theo tên máy
    if search_name:
        query = query.filter(
            db.or_(
                models.Equipment.name.ilike(f'%{search_name}%'),
                models.Equipment.code.ilike(f'%{search_name}%')
            )
        )
    
    # Tìm kiếm theo loại máy
    if search_machine_type:
        try:
            machine_type_id = int(search_machine_type)
            query = query.filter(models.Equipment.machine_type_id == machine_type_id)
        except ValueError:
            pass
    
    # Lấy danh sách thiết bị với phân trang
    equipments_pagination = query.order_by(models.Equipment.code).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # Lấy lần kiểm tra gần nhất cho mỗi thiết bị
    equipment_last_inspection = {}
    for equipment in equipments_pagination.items:
        last_record = models.InspectionRecord.query.filter_by(
            equipment_id=equipment.id
        ).order_by(models.InspectionRecord.inspection_date.desc()).first()
        
        equipment_last_inspection[equipment.id] = last_record.inspection_date if last_record else None
    
    # Lấy tất cả loại máy cho dropdown
    machine_types = models.MachineType.query.order_by(models.MachineType.name).all()
    
    return render_template('index.html', 
                         equipments_pagination=equipments_pagination,
                         equipment_last_inspection=equipment_last_inspection,
                         machine_types=machine_types,
                         search_name=search_name,
                         search_machine_type=search_machine_type)


@app.route('/inspection/<int:equipment_id>')
def inspection_form(equipment_id):
    """Form kiểm tra bảo dưỡng cho thiết bị được chọn"""
    equipment = models.Equipment.query.get_or_404(equipment_id)

    # Lấy tiêu chuẩn kiểm tra: global + tiêu chuẩn của loại máy
    criteria = []
    
    # Thêm tiêu chuẩn global
    global_criteria = models.InspectionCriteria.query.filter_by(is_global=True).order_by(models.InspectionCriteria.order).all()
    criteria.extend(global_criteria)
    
    # Thêm tiêu chuẩn của loại máy cụ thể
    if equipment.machine_type:
        machine_criteria = equipment.machine_type.criteria.order_by(models.InspectionCriteria.order).all()
        criteria.extend(machine_criteria)
    
    # Sắp xếp lại theo order
    criteria = sorted(criteria, key=lambda c: c.order)

    return render_template('inspection.html',
                           equipment=equipment,
                           criteria=criteria)


@app.route('/submit_inspection', methods=['POST'])
def submit_inspection():
    """Xử lý submit form kiểm tra"""
    equipment_id = request.form.get('equipment_id')

    if not equipment_id:
        flash('Lỗi: Không tìm thấy thông tin thiết bị', 'error')
        return redirect(url_for('index'))

    try:
        equipment_id = int(equipment_id)
        # Verify equipment exists
        equipment = models.Equipment.query.get(equipment_id)
        if not equipment:
            flash('Lỗi: Thiết bị không tồn tại', 'error')
            return redirect(url_for('index'))
    except ValueError:
        flash('Lỗi: ID thiết bị không hợp lệ', 'error')
        return redirect(url_for('index'))

    # Tạo record kiểm tra mới
    inspection_record = models.InspectionRecord()
    inspection_record.equipment_id = equipment_id
    inspection_record.inspection_date = datetime.now(TIMEZONE)
    inspection_record.inspector_name = request.form.get('inspector_name', '')
    db.session.add(inspection_record)
    db.session.flush()  # To get the ID

    # Lưu từng tiêu chí đánh giá - lấy từ evaluation_before hoặc evaluation_after
    criteria_ids = [
        key.split('_', 2)[2] for key in request.form.keys()
        if key.startswith('evaluation_before_')
    ]

    for criteria_id in criteria_ids:
        try:
            criteria_id = int(criteria_id)
        except ValueError:
            continue
        result = models.InspectionResult()
        result.record_id = inspection_record.id
        result.criteria_id = criteria_id
        result.actual_issue = request.form.get(f'actual_issue_{criteria_id}',
                                               '')
        result.root_cause = request.form.get(f'root_cause_{criteria_id}', '')
        result.countermeasure = request.form.get(
            f'countermeasure_{criteria_id}', '')
        result.responsible_person = request.form.get(
            f'responsible_person_{criteria_id}', '')
        deadline_str = request.form.get(
            f'countermeasure_deadline_{criteria_id}')
        result.countermeasure_deadline = datetime.strptime(
            deadline_str, '%Y-%m-%d').date() if deadline_str else None
        result.evaluation_before = request.form.get(
            f'evaluation_before_{criteria_id}') == 'ok'
        
        # Handle evaluation_after - can be None if not provided
        evaluation_after_value = request.form.get(f'evaluation_after_{criteria_id}')
        if evaluation_after_value == 'ok':
            result.evaluation_after = True
        elif evaluation_after_value == 'ng':
            result.evaluation_after = False
        else:
            result.evaluation_after = None
        db.session.add(result)

    try:
        db.session.commit()
        flash('Đã lưu kết quả kiểm tra thành công!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Lỗi khi lưu dữ liệu. Vui lòng thử lại!', 'error')
        print(f"Database error: {e}")  # For debugging

    return redirect(url_for('index'))


@app.route('/history')
def inspection_history():
    """Lịch sử kiểm tra với tìm kiếm"""
    from datetime import datetime as dt
    
    # Lấy tham số tìm kiếm
    equipment_code = request.args.get('equipment_code', '').strip()
    start_date = request.args.get('start_date', '').strip()
    end_date = request.args.get('end_date', '').strip()
    
    # Bắt đầu với query cơ bản
    query = models.InspectionRecord.query.join(models.Equipment)
    
    # Tìm kiếm theo mã thiết bị
    if equipment_code:
        query = query.filter(models.Equipment.code.ilike(f'%{equipment_code}%'))
    
    # Tìm kiếm theo khoảng ngày
    if start_date:
        try:
            start_dt = dt.strptime(start_date, '%Y-%m-%d')
            query = query.filter(models.InspectionRecord.inspection_date >= start_dt)
        except ValueError:
            flash('Ngày bắt đầu không hợp lệ!', 'error')
    
    if end_date:
        try:
            end_dt = dt.strptime(end_date, '%Y-%m-%d')
            # Thêm 23:59:59 để bao gồm cả ngày end_date
            end_dt = end_dt.replace(hour=23, minute=59, second=59)
            query = query.filter(models.InspectionRecord.inspection_date <= end_dt)
        except ValueError:
            flash('Ngày kết thúc không hợp lệ!', 'error')
    
    # Sắp xếp và lấy kết quả
    records = query.order_by(models.InspectionRecord.inspection_date.desc()).all()
    
    # Thống kê cho hiển thị
    total_records = len(records)
    
    return render_template('history.html', 
                         records=records,
                         total_records=total_records,
                         equipment_code=equipment_code,
                         start_date=start_date,
                         end_date=end_date)


@app.route('/inspection_results')
def inspection_results():
    """Hiển thị tất cả kết quả kiểm tra chi tiết"""
    results = models.InspectionResult.query.join(models.InspectionRecord).join(
        models.Equipment).join(models.InspectionCriteria).order_by(
            models.InspectionRecord.inspection_date.desc()).all()
    return render_template('inspection_results.html', results=results)


@app.route('/export_excel')
def export_excel():
    """Xuất kết quả kiểm tra ra file Excel"""
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill
    from openpyxl.worksheet.worksheet import Worksheet
    from flask import make_response
    import io

    # Lấy dữ liệu
    results = models.InspectionResult.query.join(models.InspectionRecord).join(
        models.Equipment).join(models.InspectionCriteria).order_by(
            models.InspectionRecord.inspection_date.desc()).all()

    # Tạo workbook và worksheet
    wb = Workbook()
    ws: Worksheet = wb.active  # type: ignore
    ws.title = "Kết quả kiểm tra"

    # Định dạng header
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092",
                              end_color="366092",
                              fill_type="solid")
    header_alignment = Alignment(horizontal="center",
                                 vertical="center",
                                 wrap_text=True)

    # Tạo headers
    headers = [
        "STT", "Mã thiết bị", "Tên thiết bị", "Hạng mục kiểm tra", "Tiêu chuẩn đánh giá", "Phương pháp kiểm tra",
        "Ghi chép thực tế vấn đề", "Đánh giá trước", "Nguyên nhân", "Đối sách",
        "Người thực hiện", "Thời gian thực hiện", "Đánh giá sau", "Ngày kiểm tra"
    ]

    # Thêm headers vào worksheet
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment

    # Thêm dữ liệu
    for row_idx, result in enumerate(results, 2):
        ws.cell(row=row_idx, column=1, value=str(row_idx - 1))
        ws.cell(row=row_idx, column=2, value=result.record.equipment.code)
        ws.cell(row=row_idx, column=3, value=result.record.equipment.name)
        ws.cell(row=row_idx, column=4, value=result.criteria.name)
        ws.cell(row=row_idx, column=5, value=result.criteria.evaluation_standard)
        ws.cell(row=row_idx, column=6, value=result.criteria.evaluation_method)
        ws.cell(row=row_idx, column=7, value=result.actual_issue or "")
        ws.cell(row=row_idx, column=8, value="OK" if result.evaluation_before else "NG")
        ws.cell(row=row_idx, column=9, value=result.root_cause or "")
        ws.cell(row=row_idx, column=10, value=result.countermeasure or "")
        ws.cell(row=row_idx, column=11, value=result.responsible_person or "")
        ws.cell(row=row_idx, column=12, value=result.countermeasure_deadline.strftime('%d/%m/%Y')
                if result.countermeasure_deadline else "")
        ws.cell(row=row_idx, column=13, value="OK" if result.evaluation_after == True else ("NG" if result.evaluation_after == False else ""))
        ws.cell(row=row_idx, column=14, value=result.record.inspection_date.strftime('%d/%m/%Y %H:%M'))

    # Tự động điều chỉnh độ rộng cột
    for col in ws.columns:
        max_length = 0
        column = col[0].column_letter
        for cell in col:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        ws.column_dimensions[column].width = adjusted_width

    # Tạo response
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    response = make_response(output.getvalue())
    response.headers[
        'Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    response.headers[
        'Content-Disposition'] = f'attachment; filename=tat_ca_ket_qua_kiem_tra_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'

    return response

@app.route('/export_equipment_excel/<equipment_code>')
def export_equipment_excel(equipment_code):
    """Xuất kết quả kiểm tra cho thiết bị cụ thể ra file Excel"""
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill
    from openpyxl.worksheet.worksheet import Worksheet
    from flask import make_response
    import io

    # Tìm thiết bị
    equipment = models.Equipment.query.filter_by(code=equipment_code).first()
    if not equipment:
        flash(f'Không tìm thấy thiết bị có mã: {equipment_code}', 'error')
        return redirect(url_for('index'))

    # Lấy kết quả kiểm tra mới nhất của từng hạng mục cho thiết bị này (giống logic trong equipment_details)
    subquery = db.session.query(
        models.InspectionResult.criteria_id,
        db.func.max(models.InspectionRecord.inspection_date).label('max_date')
    ).join(models.InspectionRecord).filter(
        models.InspectionRecord.equipment_id == equipment.id
    ).group_by(models.InspectionResult.criteria_id).subquery()

    results = models.InspectionResult.query.join(models.InspectionRecord).join(
        models.InspectionCriteria
    ).join(
        subquery,
        db.and_(
            models.InspectionResult.criteria_id == subquery.c.criteria_id,
            models.InspectionRecord.inspection_date == subquery.c.max_date
        )
    ).filter(
        models.InspectionRecord.equipment_id == equipment.id
    ).order_by(models.InspectionCriteria.order).all()

    # Tạo workbook và worksheet cho tất cả kết quả
    wb = Workbook()
    ws: Worksheet = wb.active  # type: ignore
    ws.title = "Kết quả kiểm tra"

    # Định dạng header
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092",
                              end_color="366092",
                              fill_type="solid")
    header_alignment = Alignment(horizontal="center",
                                 vertical="center",
                                 wrap_text=True)

    # Tạo headers
    headers = [
        "STT", "Hạng mục kiểm tra", "Tiêu chuẩn đánh giá", "Phương pháp kiểm tra",
        "Ghi chép thực tế vấn đề", "Đánh giá trước", "Nguyên nhân", "Đối sách",
        "Người thực hiện", "Thời gian thực hiện", "Đánh giá sau"
    ]

    # Thêm headers vào worksheet
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment

    # Thêm dữ liệu
    for row_idx, result in enumerate(results, 2):
        ws.cell(row=row_idx, column=1, value=str(row_idx - 1))
        ws.cell(row=row_idx, column=2, value=result.criteria.name)
        ws.cell(row=row_idx,
                column=3,
                value=result.criteria.evaluation_standard)
        ws.cell(row=row_idx, column=4, value=result.criteria.evaluation_method)
        ws.cell(row=row_idx,
                column=5,
                value=result.actual_issue or "")
        ws.cell(row=row_idx,
                column=6,
                value="OK" if result.evaluation_before else "NG")
        ws.cell(row=row_idx,
                column=7,
                value=result.root_cause or "")
        ws.cell(row=row_idx,
                column=8,
                value=result.countermeasure or "")
        ws.cell(row=row_idx,
                column=9,
                value=result.responsible_person or "")
        ws.cell(row=row_idx,
                column=10,
                value=result.countermeasure_deadline.strftime('%d/%m/%Y')
                if result.countermeasure_deadline else "")
        ws.cell(row=row_idx,
                column=11,
                value="OK" if result.evaluation_after == True else ("NG" if result.evaluation_after == False else ""))

    # Tự động điều chỉnh độ rộng cột
    for col in ws.columns:
        max_length = 0
        column = col[0].column_letter
        for cell in col:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        ws.column_dimensions[column].width = adjusted_width

    # Tạo response
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    response = make_response(output.getvalue())
    response.headers[
        'Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    response.headers[
        'Content-Disposition'] = f'attachment; filename=ket_qua_kiem_tra_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'

    return response

    # Tạo workbook và worksheet cho thiết bị cụ thể
    wb = Workbook()
    ws: Worksheet = wb.active  # type: ignore
    ws.title = f"Kiểm tra {equipment.code}"

    # Thêm thông tin thiết bị vào đầu file
    ws.cell(row=1, column=1, value="THÔNG TIN THIẾT BỊ")
    ws.cell(row=2, column=1, value="Mã thiết bị:")
    ws.cell(row=2, column=2, value=equipment.code)
    ws.cell(row=3, column=1, value="Tên thiết bị:")
    ws.cell(row=3, column=2, value=equipment.name)
    ws.cell(row=4, column=1, value="Chu kỳ bảo dưỡng:")
    ws.cell(row=4, column=2, value=equipment.machine_group or 'Chưa xác định')
    if results:
        ws.cell(row=5, column=1, value="Ngày kiểm tra:")
        ws.cell(row=5, column=2, value=results[0].record.inspection_date.strftime('%d/%m/%Y %H:%M'))

    # Định dạng header
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092",
                              end_color="366092",
                              fill_type="solid")
    header_alignment = Alignment(horizontal="center",
                                 vertical="center",
                                 wrap_text=True)

    # Tạo headers (bắt đầu từ hàng 7)
    headers = [
        "STT", "Hạng mục kiểm tra", "Tiêu chuẩn đánh giá", "Phương pháp kiểm tra",
        "Ghi chép thực tế vấn đề", "Đánh giá trước", "Nguyên nhân", "Đối sách",
        "Người thực hiện", "Thời gian thực hiện", "Đánh giá sau"
    ]

    # Thêm headers vào worksheet
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=7, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment

    # Thêm dữ liệu
    for row_idx, result in enumerate(results, 8):
        ws.cell(row=row_idx, column=1, value=str(row_idx - 7))
        ws.cell(row=row_idx, column=2, value=result.criteria.name)
        ws.cell(row=row_idx, column=3, value=result.criteria.evaluation_standard)
        ws.cell(row=row_idx, column=4, value=result.criteria.evaluation_method)
        ws.cell(row=row_idx, column=5, value=result.actual_issue or "")
        ws.cell(row=row_idx, column=6, value="OK" if result.evaluation_before else "NG")
        ws.cell(row=row_idx, column=7, value=result.root_cause or "")
        ws.cell(row=row_idx, column=8, value=result.countermeasure or "")
        ws.cell(row=row_idx, column=9, value=result.responsible_person or "")
        ws.cell(row=row_idx, column=10, value=result.countermeasure_deadline.strftime('%d/%m/%Y')
                if result.countermeasure_deadline else "")
        ws.cell(row=row_idx, column=11, value="OK" if result.evaluation_after == True else ("NG" if result.evaluation_after == False else ""))

    # Tự động điều chỉnh độ rộng cột
    for col in ws.columns:
        max_length = 0
        column = col[0].column_letter
        for cell in col:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        ws.column_dimensions[column].width = adjusted_width

    # Tạo response
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    response = make_response(output.getvalue())
    response.headers[
        'Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    response.headers[
        'Content-Disposition'] = f'attachment; filename=kiem_tra_{equipment.code}_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'

    return response


@app.route('/add_criteria', methods=['GET', 'POST'])
def add_criteria():
    """Thêm tiêu chuẩn kiểm tra mới"""
    if request.method == 'POST':
        try:
            criteria = models.InspectionCriteria()
            criteria.name = request.form.get('name', '').strip()
            criteria.evaluation_standard = request.form.get(
                'evaluation_standard', '').strip()
            criteria.evaluation_method = request.form.get(
                'evaluation_method', '').strip()
            order_value = request.form.get('order', '0').strip()
            criteria.order = int(order_value) if order_value else 0

            if not criteria.name or not criteria.evaluation_standard or not criteria.evaluation_method:
                flash('Vui lòng điền đầy đủ các trường bắt buộc!', 'error')
                machine_types = models.MachineType.query.order_by(models.MachineType.name).all()
                return render_template('add_criteria.html', machine_types=machine_types)

            # Xử lý is_global
            is_global = request.form.get('is_global') == 'on'
            criteria.is_global = is_global
            
            db.session.add(criteria)
            db.session.flush()  # Để lấy ID

            # Nếu không phải global, gán machine types
            if not is_global:
                selected_machine_types = request.form.getlist('machine_types')
                for mt_id in selected_machine_types:
                    machine_type = models.MachineType.query.get(int(mt_id))
                    if machine_type:
                        criteria.machine_types.append(machine_type)

            db.session.commit()
            flash('Đã thêm hạng mục kiểm tra thành công!', 'success')
            return redirect(url_for('index'))

        except Exception as e:
            db.session.rollback()
            flash('Lỗi khi lưu dữ liệu. Vui lòng thử lại!', 'error')
            print(f"Database error: {e}")

    # GET request: hiển thị form
    machine_types = models.MachineType.query.order_by(models.MachineType.name).all()
    return render_template('add_criteria.html', machine_types=machine_types)


@app.route('/add_equipment', methods=['GET', 'POST'])
def add_equipment():
    """Thêm thiết bị mới"""
    if request.method == 'POST':
        try:
            equipment = models.Equipment()
            equipment.code = request.form.get('code', '').strip()
            equipment.name = request.form.get('name', '').strip()
            equipment.description = request.form.get('description', '').strip()
            equipment.location = request.form.get('location', '').strip()
            
            machine_type_id = request.form.get('machine_type_id')
            if machine_type_id and machine_type_id != '':
                equipment.machine_type_id = int(machine_type_id)
            
            if not equipment.code or not equipment.name:
                flash('Vui lòng điền mã máy và tên máy!', 'error')
                machine_types = models.MachineType.query.order_by(models.MachineType.name).all()
                return render_template('add_equipment.html', machine_types=machine_types)
            
            # Kiểm tra mã máy đã tồn tại chưa
            existing = models.Equipment.query.filter_by(code=equipment.code).first()
            if existing:
                flash(f'Mã máy "{equipment.code}" đã tồn tại!', 'error')
                machine_types = models.MachineType.query.order_by(models.MachineType.name).all()
                return render_template('add_equipment.html', machine_types=machine_types)
            
            db.session.add(equipment)
            db.session.commit()
            flash('Đã thêm thiết bị thành công!', 'success')
            return redirect(url_for('index'))
            
        except Exception as e:
            db.session.rollback()
            flash('Lỗi khi lưu dữ liệu. Vui lòng thử lại!', 'error')
            print(f"Database error: {e}")
    
    # GET request: hiển thị form
    machine_types = models.MachineType.query.order_by(models.MachineType.name).all()
    return render_template('add_equipment.html', machine_types=machine_types)


@app.route('/api/equipment_search')
def equipment_search():
    """API để tìm kiếm thiết bị cho dropdown"""
    query = request.args.get('q', '').strip()
    if not query or len(query) < 2:
        return {'results': []}

    equipments = models.Equipment.query.filter(
        models.Equipment.code.ilike(f'%{query}%')).limit(10).all()

    results = []
    for equipment in equipments:
        results.append({
            'id': equipment.id,
            'code': equipment.code,
            'name': equipment.name,
            'location': equipment.location or ''
        })

    return {'results': results}


@app.route('/api/criteria/<machine_type_selection>')
def get_criteria_by_machine_type(machine_type_selection):
    """API để lấy tiêu chuẩn kiểm tra theo loại máy"""
    try:
        criteria = []
        
        if machine_type_selection == 'global':
            # Lấy tiêu chuẩn global
            criteria = models.InspectionCriteria.query.filter_by(is_global=True).order_by(models.InspectionCriteria.order).all()
        else:
            # Lấy tiêu chuẩn theo loại máy cụ thể
            machine_type_id = int(machine_type_selection)
            machine_type = models.MachineType.query.get(machine_type_id)
            if machine_type:
                criteria = machine_type.criteria.order_by(models.InspectionCriteria.order).all()
        
        results = []
        for criterion in criteria:
            results.append({
                'id': criterion.id,
                'name': criterion.name,
                'evaluation_standard': criterion.evaluation_standard,
                'evaluation_method': criterion.evaluation_method,
                'order': criterion.order
            })
        
        return {'success': True, 'criteria': results}
    except Exception as e:
        return {'success': False, 'message': f'Lỗi khi tải hạng mục: {str(e)}'}


@app.route('/api/criteria', methods=['POST'])
def create_criteria():
    """API để tạo tiêu chuẩn kiểm tra mới"""
    try:
        data = request.get_json()
        
        criteria = models.InspectionCriteria()
        criteria.name = data.get('name', '').strip()
        criteria.evaluation_standard = data.get('evaluation_standard', '').strip()
        criteria.evaluation_method = data.get('evaluation_method', '').strip()
        criteria.order = int(data.get('order', 0))
        
        machine_type_selection = data.get('machine_type', '')
        
        if machine_type_selection == 'global':
            criteria.is_global = True
        else:
            criteria.is_global = False
            machine_type_id = int(machine_type_selection)
            machine_type = models.MachineType.query.get(machine_type_id)
            if machine_type:
                criteria.machine_types.append(machine_type)
        
        db.session.add(criteria)
        db.session.commit()
        
        return {'success': True, 'message': 'Đã thêm hạng mục thành công!'}
    except Exception as e:
        db.session.rollback()
        return {'success': False, 'message': f'Lỗi khi thêm hạng mục: {str(e)}'}


@app.route('/api/criteria/<int:criteria_id>', methods=['PUT'])
def update_criteria(criteria_id):
    """API để cập nhật tiêu chuẩn kiểm tra"""
    try:
        criteria = models.InspectionCriteria.query.get_or_404(criteria_id)
        data = request.get_json()
        
        criteria.name = data.get('name', '').strip()
        criteria.evaluation_standard = data.get('evaluation_standard', '').strip()
        criteria.evaluation_method = data.get('evaluation_method', '').strip()
        criteria.order = int(data.get('order', 0))
        
        db.session.commit()
        
        return {'success': True, 'message': 'Đã cập nhật tiêu chuẩn thành công!'}
    except Exception as e:
        db.session.rollback()
        return {'success': False, 'message': f'Lỗi khi cập nhật tiêu chuẩn: {str(e)}'}


@app.route('/api/criteria/<int:criteria_id>', methods=['DELETE'])
def delete_criteria(criteria_id):
    """API để xóa tiêu chuẩn kiểm tra"""
    try:
        criteria = models.InspectionCriteria.query.get_or_404(criteria_id)
        
        # Kiểm tra xem tiêu chuẩn có đang được sử dụng không
        results_count = models.InspectionResult.query.filter_by(criteria_id=criteria_id).count()
        if results_count > 0:
            return {'success': False, 'message': f'Không thể xóa tiêu chuẩn này vì đã có {results_count} kết quả kiểm tra liên quan!'}
        
        db.session.delete(criteria)
        db.session.commit()
        
        return {'success': True, 'message': 'Đã xóa tiêu chuẩn thành công!'}
    except Exception as e:
        db.session.rollback()
        return {'success': False, 'message': f'Lỗi khi xóa tiêu chuẩn: {str(e)}'}


@app.route('/equipment_criteria/<equipment_code>')
def equipment_criteria(equipment_code):
    """Hiển thị bảng tiêu chuẩn kiểm tra cho thiết bị"""
    equipment = models.Equipment.query.filter_by(code=equipment_code).first()
    if not equipment:
        flash(f'Không tìm thấy thiết bị có mã: {equipment_code}', 'error')
        return redirect(url_for('index'))

    # Lấy bản ghi kiểm tra gần nhất cho thiết bị này
    latest_record = models.InspectionRecord.query.filter_by(
        equipment_id=equipment.id).order_by(
            models.InspectionRecord.inspection_date.desc()).first()

    inspection_results = []
    if latest_record:
        # Lấy kết quả kiểm tra từ bản ghi gần nhất
        inspection_results = db.session.query(
            models.InspectionResult, models.InspectionCriteria,
            models.InspectionRecord).join(
                models.InspectionCriteria, models.InspectionResult.criteria_id
                == models.InspectionCriteria.id).join(
                    models.InspectionRecord, models.InspectionResult.record_id
                    == models.InspectionRecord.id).filter(
                        models.InspectionResult.record_id ==
                        latest_record.id).order_by(
                            models.InspectionCriteria.order).all()

    # Nếu chưa có kết quả kiểm tra, lấy tiêu chuẩn để hiển thị form trống
    if not inspection_results:
        criteria = []
        
        # Thêm tiêu chuẩn global
        global_criteria = models.InspectionCriteria.query.filter_by(is_global=True).order_by(models.InspectionCriteria.order).all()
        criteria.extend(global_criteria)
        
        # Thêm tiêu chuẩn của loại máy cụ thể
        if equipment.machine_type:
            machine_criteria = equipment.machine_type.criteria.order_by(models.InspectionCriteria.order).all()
            criteria.extend(machine_criteria)
        
        # Sắp xếp lại theo order
        criteria = sorted(criteria, key=lambda c: c.order)

        return render_template('equipment_criteria.html',
                               equipment=equipment,
                               criteria=criteria,
                               inspection_results=[])

    return render_template('equipment_criteria.html',
                           equipment=equipment,
                           criteria=[],
                           inspection_results=inspection_results)


@app.route('/equipment_details/<equipment_code>')
def equipment_details(equipment_code):
    """Hiển thị kết quả kiểm tra chi tiết của thiết bị cụ thể"""
    equipment = models.Equipment.query.filter_by(code=equipment_code).first()
    if not equipment:
        flash(f'Không tìm thấy thiết bị có mã: {equipment_code}', 'error')
        return redirect(url_for('index'))

    # Lấy kết quả kiểm tra mới nhất của từng hạng mục cho thiết bị này
    # Sử dụng subquery để lấy ngày kiểm tra mới nhất cho từng criteria_id
    subquery = db.session.query(
        models.InspectionResult.criteria_id,
        db.func.max(models.InspectionRecord.inspection_date).label(
            'max_date')).join(models.InspectionRecord).filter(
                models.InspectionRecord.equipment_id == equipment.id).group_by(
                    models.InspectionResult.criteria_id).subquery()

    # Lấy kết quả kiểm tra với ngày mới nhất cho từng hạng mục
    results = models.InspectionResult.query.join(models.InspectionRecord).join(
        models.InspectionCriteria).join(
            subquery,
            db.and_(
                models.InspectionResult.criteria_id == subquery.c.criteria_id,
                models.InspectionRecord.inspection_date == subquery.c.max_date)
        ).filter(
            models.InspectionRecord.equipment_id == equipment.id).order_by(
                models.InspectionCriteria.order).all()

    return render_template('equipment_inspection_details.html',
                           equipment=equipment,
                           results=results)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)

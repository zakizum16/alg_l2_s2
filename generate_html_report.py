"""Generate HTML report with all compression results."""
import csv
import base64
from pathlib import Path


def read_csv_data(csv_path):
    """Read CSV file into list of dicts."""
    data = []
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            data.append(row)
    return data


def encode_image(image_path):
    """Encode image to base64 for embedding."""
    with open(image_path, 'rb') as f:
        return base64.b64encode(f.read()).decode()


def format_number(num_str, decimals=2):
    """Format number for display."""
    try:
        num = float(num_str)
        if num > 1000000:
            return f"{num/1000000:.2f}M"
        elif num > 1000:
            return f"{num/1000:.1f}K"
        else:
            return f"{num:.{decimals}f}"
    except:
        return num_str


def get_image_dirs():
    """Get all image directories in lab2_outputs."""
    out_dir = Path('lab2_outputs')
    dirs = sorted([d for d in out_dir.iterdir() if d.is_dir() and d.name not in ['test_binary', 'test_color', 'test_gray']])
    return dirs


def create_html_report():
    """Generate complete HTML report."""
    
    # Read summary data
    summary_csv = Path('lab2_outputs/summary_quality_vs_size.csv')
    summary_data = read_csv_data(summary_csv)
    
    # Get all image directories
    image_dirs = get_image_dirs()
    
    # Encode main graph
    graph_path = Path('lab2_outputs/quality_vs_size.png')
    graph_b64 = encode_image(graph_path) if graph_path.exists() else None
    
    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Отчет о сжатии JPEG изображений</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            line-height: 1.6;
            color: #333;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 20px;
        }}
        
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 10px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.2);
            overflow: hidden;
        }}
        
        header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 40px 20px;
            text-align: center;
        }}
        
        header h1 {{
            font-size: 2.5em;
            margin-bottom: 10px;
        }}
        
        header p {{
            font-size: 1.1em;
            opacity: 0.9;
        }}
        
        .content {{
            padding: 40px;
        }}
        
        .stats {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 40px;
        }}
        
        .stat-card {{
            background: #f8f9fa;
            padding: 20px;
            border-radius: 8px;
            border-left: 4px solid #667eea;
            text-align: center;
        }}
        
        .stat-card h3 {{
            color: #667eea;
            font-size: 2em;
            margin-bottom: 10px;
        }}
        
        .stat-card p {{
            color: #666;
            font-size: 0.9em;
        }}
        
        section {{
            margin-bottom: 50px;
        }}
        
        h2 {{
            color: #667eea;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 2px solid #667eea;
        }}
        
        h3 {{
            color: #764ba2;
            margin-top: 20px;
            margin-bottom: 15px;
        }}
        
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            border-radius: 8px;
            overflow: hidden;
        }}
        
        table thead {{
            background: #667eea;
            color: white;
        }}
        
        table th {{
            padding: 15px;
            text-align: left;
            font-weight: 600;
        }}
        
        table td {{
            padding: 12px 15px;
            border-bottom: 1px solid #eee;
        }}
        
        table tbody tr:hover {{
            background: #f8f9fa;
        }}
        
        table tbody tr:last-child td {{
            border-bottom: none;
        }}
        
        .graph-container {{
            text-align: center;
            margin: 30px 0;
        }}
        
        .graph-container img {{
            max-width: 100%;
            height: auto;
            border-radius: 8px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.15);
        }}
        
        .image-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 20px;
            margin: 20px 0;
        }}
        
        .image-card {{
            border: 1px solid #eee;
            border-radius: 8px;
            overflow: hidden;
            box-shadow: 0 4px 12px rgba(0,0,0,0.1);
            transition: transform 0.3s;
        }}
        
        .image-card:hover {{
            transform: translateY(-5px);
            box-shadow: 0 8px 20px rgba(0,0,0,0.15);
        }}
        
        .image-card img {{
            width: 100%;
            height: 250px;
            object-fit: cover;
        }}
        
        .image-card-caption {{
            padding: 15px;
            background: #f8f9fa;
            text-align: center;
            font-weight: 600;
            color: #667eea;
        }}
        
        .image-comparison {{
            display: grid;
            grid-template-columns: 1fr 1fr 1fr 1fr;
            gap: 15px;
            margin: 20px 0;
        }}
        
        @media (max-width: 768px) {{
            .image-comparison {{
                grid-template-columns: 1fr 1fr;
            }}
            
            header h1 {{
                font-size: 1.8em;
            }}
        }}
        
        .conclusion {{
            background: #f8f9fa;
            padding: 30px;
            border-radius: 8px;
            border-left: 4px solid #667eea;
        }}
        
        .conclusion h3 {{
            margin-top: 0;
        }}
        
        .conclusion ul {{
            margin-left: 20px;
        }}
        
        .conclusion li {{
            margin-bottom: 10px;
        }}
        
        footer {{
            background: #f8f9fa;
            padding: 20px;
            text-align: center;
            color: #666;
            border-top: 1px solid #eee;
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>📊 Отчет о сжатии изображений</h1>
            <p>JPEG-подобный алгоритм компрессии</p>
        </header>
        
        <div class="content">
            <!-- Statistics -->
            <div class="stats">
                <div class="stat-card">
                    <h3>{len(image_dirs)}</h3>
                    <p>Изображений</p>
                </div>
                <div class="stat-card">
                    <h3>10</h3>
                    <p>Уровней качества</p>
                </div>
                <div class="stat-card">
                    <h3>{len(summary_data)}</h3>
                    <p>Результатов</p>
                </div>
                <div class="stat-card">
                    <h3>Q10-Q100</h3>
                    <p>Диапазон качества</p>
                </div>
            </div>
            
            <!-- Summary Table -->
            <section>
                <h2>📈 Общие результаты</h2>
                <table>
                    <thead>
                        <tr>
                            <th>Изображение</th>
                            <th>Качество</th>
                            <th>Размер (байт)</th>
                            <th>Коэфф. сжатия</th>
                        </tr>
                    </thead>
                    <tbody>
"""
    
    # Add summary data (sample - first 20 rows)
    for row in summary_data[:20]:
        image = row['image'].replace('_', ' ').title()
        quality = row['quality']
        size = format_number(row['compressed_size_bytes'], 0)
        ratio = f"{float(row['compression_ratio']):.2f}x"
        html += f"""                        <tr>
                            <td>{image}</td>
                            <td>{quality}</td>
                            <td>{size}</td>
                            <td>{ratio}</td>
                        </tr>
"""
    
    html += """                    </tbody>
                </table>
            </section>
            
            <!-- Main Graph -->
            <section>
                <h2>📊 График зависимости</h2>
                <p>Размер сжатого файла в зависимости от параметра качества для всех изображений:</p>
                <div class="graph-container">
"""
    
    if graph_b64:
        html += f'                    <img src="data:image/png;base64,{graph_b64}" alt="Quality vs Size Graph">'
    
    html += """                </div>
            </section>
            
"""
    
    # Add sections for each image
    for image_dir in image_dirs:
        if image_dir.is_dir() and (image_dir / 'quality_vs_size.csv').exists():
            image_name = image_dir.name
            clean_name = image_name.replace('_', ' ').title()
            
            html += f"""            <!-- {clean_name} Section -->
            <section>
                <h2>🖼️ {clean_name}</h2>
"""
            
            # Read CSV
            csv_path = image_dir / 'quality_vs_size.csv'
            data = read_csv_data(csv_path)
            
            # Original image
            orig_img_path = image_dir / f"{image_name}_original.png"
            if orig_img_path.exists():
                orig_b64 = encode_image(orig_img_path)
                html += f"""                <h3>Исходное изображение</h3>
                <div class="graph-container">
                    <img src="data:image/png;base64,{orig_b64}" alt="Original" style="max-width: 400px;">
                </div>
"""
            
            # Quality vs Size Table
            html += f"""                <h3>Результаты сжатия</h3>
                <table>
                    <thead>
                        <tr>
                            <th>Качество</th>
                            <th>Размер (байт)</th>
                            <th>Коэфф. сжатия</th>
                        </tr>
                    </thead>
                    <tbody>
"""
            
            for row in data:
                quality = row['quality']
                size = format_number(row['compressed_size_bytes'], 0)
                ratio = f"{float(row['compression_ratio']):.2f}x"
                html += f"""                        <tr>
                            <td>Q{quality}</td>
                            <td>{size}</td>
                            <td>{ratio}</td>
                        </tr>
"""
            
            html += """                    </tbody>
                </table>
"""
            
            # Decoded images
            html += """                <h3>Восстановленные изображения</h3>
                <div class="image-comparison">
"""
            
            for quality in [10, 50, 80, 100]:
                decoded_path = image_dir / f"{image_name}_q{quality}_decoded.png"
                if decoded_path.exists():
                    decoded_b64 = encode_image(decoded_path)
                    html += f"""                    <div class="image-card">
                        <img src="data:image/png;base64,{decoded_b64}" alt="Q{quality}">
                        <div class="image-card-caption">Q{quality}</div>
                    </div>
"""
            
            html += """                </div>
            </section>
"""
    
    # Conclusion
    html += """            <!-- Conclusion -->
            <section class="conclusion">
                <h3>📌 Выводы</h3>
                <ul>
                    <li><strong>Эффективность:</strong> JPEG-подобный алгоритм достигает хороших результатов сжатия для различных типов изображений.</li>
                    <li><strong>Зависимость от типа:</strong> Коэффициент сжатия зависит от типа изображения и выбранного качества.</li>
                    <li><strong>Частотная информация:</strong> Изображения с низкой частотной энергией (градиенты) сжимаются лучше.</li>
                    <li><strong>Шум:</strong> Шумные изображения сжимаются хуже из-за высокой частотной информации.</li>
                    <li><strong>Оптимальное качество:</strong> При качестве 50-80 достигается хороший баланс между размером и качеством.</li>
                </ul>
                
                <h3 style="margin-top: 20px;">🎯 Рекомендации</h3>
                <ul>
                    <li><strong>Критичное качество:</strong> Для критичных по качеству изображений использовать качество ≥ 80</li>
                    <li><strong>Веб:</strong> Для веб-использования рекомендуется качество 50-70</li>
                    <li><strong>Архивирование:</strong> Для архивирования можно использовать качество 30-50</li>
                    <li><strong>Шумные изображения:</strong> Требуют более высокого качества для приемлемых результатов</li>
                </ul>
            </section>
        </div>
        
        <footer>
            <p>Лабораторная работа №2 | JPEG-подобная компрессия изображений</p>
            <p>Дата создания: 18 апреля 2026</p>
        </footer>
    </div>
</body>
</html>
"""
    
    # Write to file
    output_file = Path('lab2_report.html')
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html)
    
    print(f"✓ HTML report created: {output_file}")
    print(f"  Total images: {len(image_dirs)}")
    print(f"  All images embedded in HTML")
    print(f"\n📂 Open in browser: {output_file.absolute()}")


if __name__ == '__main__':
    import os
    os.chdir(Path(__file__).parent)
    create_html_report()

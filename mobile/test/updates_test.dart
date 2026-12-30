import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:guardian_mobile/updates.dart';

void main(){
 test('Mobile release ordering and invalid paths',(){
  expect(newer('0.10.0','0.9.0'),isTrue);
  expect(newer('0.4.0','0.4.0'),isFalse);
  expect(newer('0.3.9','0.4.0'),isFalse);
  expect(()=>parts('../0.4.0'),throwsFormatException);
 });
 test('Validate the mobile release metadata before downloading',(){
  final data={'version':'0.5.0','sha256':'a'*64,'size':3000,'history':[]};
  expect(manifest(utf8.encode(jsonEncode(data)))['version'],'0.5.0');
  for(final bad in [{'size':0},{'size':400000000},{'sha256':'bad'}]){
    expect(()=>manifest(utf8.encode(jsonEncode({...data,...bad}))),throwsFormatException);
  }
 });
}
